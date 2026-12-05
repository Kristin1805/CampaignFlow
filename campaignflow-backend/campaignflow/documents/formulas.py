from copy import deepcopy
from decimal import Context, Decimal, DecimalException, ROUND_HALF_EVEN, localcontext

from django.core.exceptions import ValidationError

from campaignflow.documents.constants import (
    MAX_TABLE_FORMULA_DEPTH, MAX_TABLE_FORMULA_NODES,
    MAX_TABLE_FORMULA_OPERANDS, MAX_TABLE_FORMULA_DEPENDENCIES,
    TABLE_DECIMAL_PLACES, TABLE_MAX_ABSOLUTE_VALUE,
    TABLE_NUMERIC_FIELD_TYPES, TABLE_SUPPORTED_CURRENCIES,
)
from campaignflow.documents.enums import DocumentFieldType, TableFormulaOperation


class TableFormulaEngine:
    """Deterministic, row-local calculation engine."""

    OPERATIONS = frozenset(TableFormulaOperation.values)

    TWO_OPERAND_OPERATIONS = {
        TableFormulaOperation.SUBTRACT,
        TableFormulaOperation.DIVIDE,
        TableFormulaOperation.PERCENTAGE,
    }

    SAME_UNIT_OPERATIONS = {
        TableFormulaOperation.ADD,
        TableFormulaOperation.SUBTRACT,
        TableFormulaOperation.MIN,
        TableFormulaOperation.MAX,
    }

    QUANTIZER = Decimal((0, (1,), -TABLE_DECIMAL_PLACES))
    ARITHMETIC_PRECISION = 40

    def __init__(self, *, columns, formulas=None):
        if not isinstance(columns, list) or any(not isinstance(column, dict) or not isinstance(column.get("id"), str) or "type" not in column for column in columns):
            raise ValidationError("Invalid formula column definitions.")
        self.columns = {column["id"]: deepcopy(column) for column in columns}
        if len(self.columns) != len(columns):
            raise ValidationError("Duplicate formula column identifiers.")

        self.formulas = deepcopy(formulas) if formulas is not None else {}

        if not isinstance(self.formulas, dict):
            raise ValidationError("Formulas must be an object.")

        self.calculated_columns = {
            column_id
            for column_id, column in self.columns.items()
            if column["type"] == DocumentFieldType.CALCULATED
        }

        if set(self.formulas) != self.calculated_columns:
            raise ValidationError("Every calculated column must have exactly one formula.")

        self.dependencies = {}
        self.order = []

        self.validate_formulas()
        self.build_evaluation_order()
        self.validate_formula_units()

    @classmethod
    def number(cls, value):
        if type(value) not in (str, int, float):
            raise ValidationError("Invalid numeric operand.")

        if type(value) is int and value.bit_length() > 220:
            raise ValidationError("Numeric operand is too long.")

        if len(str(value)) > 64:
            raise ValidationError("Numeric operand is too long.")

        try:
            number = Decimal(str(value))

            cls.validate_number_range(number)

            if number.as_tuple().exponent < -TABLE_DECIMAL_PLACES:
                raise ValidationError("Numeric operand has too many decimal places.")

            return number

        except DecimalException as exc:
            raise ValidationError("Invalid numeric operand.") from exc

    @staticmethod
    def validate_number_range(value):
        if not value.is_finite():
            raise ValidationError("Numeric value must be finite.")

        if value.copy_abs() > TABLE_MAX_ABSOLUTE_VALUE:
            raise ValidationError("Numeric value is outside the supported range.")

    def validate_formulas(self):
        for column_id, expression in self.formulas.items():
            dependencies = set()
            count = [0]

            self.validate_expression(expression, dependencies, count)

            if len(dependencies) > MAX_TABLE_FORMULA_DEPENDENCIES:
                raise ValidationError(f"Formula '{column_id}' has too many dependencies.")

            self.dependencies[column_id] = dependencies

    def validate_expression(self, node, deps, count, depth=1):
        count[0] += 1

        if depth > MAX_TABLE_FORMULA_DEPTH:
            raise ValidationError("Formula nesting depth exceeded.")

        if count[0] > MAX_TABLE_FORMULA_NODES:
            raise ValidationError("Formula node limit exceeded.")

        if not isinstance(node, dict):
            raise ValidationError("Formula node must be an object.")

        if set(node) == {"column"}:
            column_id = node["column"]

            if not isinstance(column_id, str) or column_id not in self.columns:
                raise ValidationError("Formula references an unknown column.")

            if self.columns[column_id]["type"] not in TABLE_NUMERIC_FIELD_TYPES:
                raise ValidationError("Formula references a non-numeric column.")

            deps.add(column_id)
            return

        if set(node) == {"value"}:
            self.number(node["value"])
            return

        operation = node.get("operation")
        operands = node.get("operands")

        if not isinstance(operation, str) or operation not in self.OPERATIONS:
            raise ValidationError("Unsupported formula operation.")

        if not isinstance(operands, list):
            raise ValidationError("Formula operands must be a list.")

        if set(node) - {"operation", "operands", "precision"}:
            raise ValidationError("Unknown formula properties.")

        if "precision" in node and operation != TableFormulaOperation.ROUND:
            raise ValidationError("Precision is only supported by ROUND.")

        operand_count = len(operands)

        if not 1 <= operand_count <= MAX_TABLE_FORMULA_OPERANDS:
            raise ValidationError("Invalid formula operand count.")

        if operation in self.TWO_OPERAND_OPERATIONS and operand_count != 2:
            raise ValidationError("Formula operation requires exactly two operands.")

        if operation == TableFormulaOperation.ROUND and operand_count != 1:
            raise ValidationError("ROUND requires exactly one operand.")

        precision = node.get("precision", 0)

        if type(precision) is not int or not 0 <= precision <= TABLE_DECIMAL_PLACES:
            raise ValidationError("Invalid rounding precision.")

        for operand in operands:
            self.validate_expression(operand, deps, count, depth + 1)

    def build_evaluation_order(self):
        visiting = set()
        visited = set()

        def visit(column_id):
            if column_id in visiting:
                raise ValidationError("Circular formula dependency.")

            if column_id in visited:
                return

            visiting.add(column_id)

            dependencies = self.dependencies[column_id] & self.calculated_columns

            for dependency in sorted(dependencies):
                visit(dependency)

            visiting.remove(column_id)
            visited.add(column_id)

            self.order.append(column_id)

        for column_id in sorted(self.formulas):
            visit(column_id)

    def get_affected_columns(self, changed_columns):
        affected = set(changed_columns)
        calculated = []

        for column_id in self.order:
            unit_dependencies = {self.columns[key].get("currency_column") for key in self.dependencies[column_id]}
            if column_id in affected or (self.dependencies[column_id] | unit_dependencies) & affected:
                affected.add(column_id)
                calculated.append(column_id)

        return calculated

    def get_column_unit(self, column_id, values=None):
        column = self.columns[column_id]
        field_type = column["type"]

        if field_type not in {
            DocumentFieldType.CURRENCY,
            DocumentFieldType.CALCULATED,
        }:
            return None

        currency = column.get("currency")

        if currency is not None:
            if not isinstance(currency, str) or currency not in TABLE_SUPPORTED_CURRENCIES:
                raise ValidationError("Unsupported formula currency.")

            return currency

        currency_column = column.get("currency_column")

        if currency_column:
            if values is None:
                return f"dynamic:{currency_column}"

            currency = values.get(currency_column)

            if currency is None:
                raise ValidationError("Row currency is required for a monetary calculation.")

            if not isinstance(currency, str) or currency not in TABLE_SUPPORTED_CURRENCIES:
                raise ValidationError("Invalid row currency.")

            return currency

        if field_type == DocumentFieldType.CURRENCY:
            return "unspecified_currency"

        return None

    @staticmethod
    def units_compatible(left, right, static=False):
        if left == right:
            return True

        if left is None or right is None:
            return False

        if static and (
            left.startswith("dynamic:")
            or right.startswith("dynamic:")
        ):
            return True

        return False

    def infer_expression_unit(self, node, values=None):
        if "column" in node:
            return self.get_column_unit(node["column"], values)

        if "value" in node:
            return None

        operation = node["operation"]

        units = [
            self.infer_expression_unit(operand, values)
            for operand in node["operands"]
        ]

        static = values is None

        if operation in self.SAME_UNIT_OPERATIONS:
            first_unit = units[0]

            for unit in units[1:]:
                if not self.units_compatible(first_unit, unit, static=static):
                    raise ValidationError("Formula operands have incompatible currencies or units.")

            return first_unit

        if operation == TableFormulaOperation.MULTIPLY:
            currency_units = [
                unit for unit in units if unit is not None
            ]

            if len(currency_units) > 1:
                raise ValidationError("Multiplication of two monetary values is not supported.")

            return currency_units[0] if currency_units else None

        if operation == TableFormulaOperation.DIVIDE:
            numerator_unit, denominator_unit = units

            if denominator_unit is None:
                return numerator_unit

            if self.units_compatible(
                numerator_unit, denominator_unit, static=static,
            ):
                return None

            raise ValidationError("Division requires compatible currencies.")

        if operation == TableFormulaOperation.PERCENTAGE:
            if not self.units_compatible(units[0], units[1], static=static):
                raise ValidationError("Percentage requires compatible operand units.")

            return None

        if operation == TableFormulaOperation.ROUND:
            return units[0]

        raise ValidationError("Unsupported formula operation.")

    def validate_formula_units(self):
        for column_id in self.order:
            expected_unit = self.get_column_unit(column_id)

            actual_unit = self.infer_expression_unit(self.formulas[column_id])

            if not self.units_compatible(expected_unit, actual_unit, static=True):
                raise ValidationError(f"Formula result unit does not match column '{column_id}'.")

    def validate_row_formula_units(self, *, column_id, values):
        expected_unit = self.get_column_unit(column_id, values)

        actual_unit = self.infer_expression_unit(self.formulas[column_id], values)

        if not self.units_compatible(expected_unit, actual_unit):
            raise ValidationError(f"Formula '{column_id}' contains incompatible row currencies.")

    def evaluate(self, node, values):
        if "column" in node:
            value = values.get(node["column"])

            return None if value is None else self.number(value)

        if "value" in node:
            return self.number(node["value"])

        args = [
            self.evaluate(operand, values)
            for operand in node["operands"]
        ]

        if any(value is None for value in args):
            return None

        operation = node["operation"]

        if operation == TableFormulaOperation.ADD:
            result = Decimal(0)

            for value in args:
                result += value
                self.validate_number_range(result)

        elif operation == TableFormulaOperation.SUBTRACT:
            result = args[0] - args[1]

        elif operation == TableFormulaOperation.MULTIPLY:
            result = Decimal(1)

            for value in args:
                result *= value
                self.validate_number_range(result)

        elif operation == TableFormulaOperation.DIVIDE:
            if args[1] == 0:
                return None

            result = args[0] / args[1]

        elif operation == TableFormulaOperation.PERCENTAGE:
            if args[1] == 0:
                return None

            result = args[0] / args[1] * Decimal(100)

        elif operation == TableFormulaOperation.MIN:
            result = min(args)

        elif operation == TableFormulaOperation.MAX:
            result = max(args)

        elif operation == TableFormulaOperation.ROUND:
            precision = node.get("precision", 0)

            result = args[0].quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_EVEN)

        else:
            raise ValidationError("Unsupported formula operation.")

        self.validate_number_range(result)

        return result

    def serialize_result(self, value):
        if value is None:
            return None

        self.validate_number_range(value)

        rounded = value.quantize(self.QUANTIZER, rounding=ROUND_HALF_EVEN)

        if rounded == 0:
            rounded = abs(rounded)

        self.validate_number_range(rounded)

        return format(rounded, "f")

    def recalculate(self, values):
        if not isinstance(values, dict):
            raise ValidationError("Row values must be an object.")

        result = dict(values)

        try:
            with localcontext(Context(prec=self.ARITHMETIC_PRECISION, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999)):

                for column_id in self.order:
                    value = self.evaluate(self.formulas[column_id], result)

                    if value is not None:
                        self.validate_row_formula_units(column_id=column_id, values=result)

                    result[column_id] = self.serialize_result(value)

        except DecimalException as exc:
            raise ValidationError("Formula arithmetic failed.") from exc

        return result