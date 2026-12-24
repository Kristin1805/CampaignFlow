from django.db import connections
from .middleware import QueryMetrics


class QueryBudgetMixin:
    def measure(self, callback, *, using="default"):
        metrics = QueryMetrics()
        with connections[using].execute_wrapper(metrics):
            result = callback()
            if hasattr(result, "render"):
                result.render()
        return result, metrics.count

    def assert_query_budget(self, callback, *, max_queries, using="default"):
        result, count = self.measure(callback, using=using)
        self.assertLessEqual(count, max_queries, f"Executed {count} queries; budget {max_queries}.")
        return result

    def assert_query_growth(self, small_callback, large_callback, *, max_growth=3, using="default"):
        small, first = self.measure(small_callback, using=using)
        large, second = self.measure(large_callback, using=using)
        self.assertLessEqual(second-first, max_growth, f"Query count grew from {first} to {second}.")
        return small, large
