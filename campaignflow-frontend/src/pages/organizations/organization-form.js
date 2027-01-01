import { el } from '../../utils/ui-dom.js';
import { createInput, createCheckbox, createButton, createAlert, setButtonLoading } from '../../components/ui.js';
import { DAY_LABELS, DEFAULT_WORKSPACE, organizationError } from '../../utils/organization-data.js';
import { workspacePayload } from '../../services/organizations.js';

export function createOrganizationForm({ scope, initial = DEFAULT_WORKSPACE, submitLabel, onSubmit }) {
    const name = createInput({ label:'Agency name', name:'name', required:true, maxLength:150, value:initial.name });
    const zone = createInput({ label:'Time zone', name:'timezone', required:true, maxLength:64, value:initial.timezone, hint:'IANA time zone, e.g. Europe/Sofia or UTC.' });
    const hours = createInput({ label:'Working hours per day', name:'working_hours_per_day', type:'number', min:1, max:24, step:1, required:true, value:initial.working_hours_per_day });
    const days = DAY_LABELS.map((label, index)=>createCheckbox({ label, checked:initial.working_days.includes(index), name:'working_days', value:index }));
    const dayError = el('p',{className:'cf-field__error',attrs:{'aria-live':'polite',hidden:true}});
    const dayset = el('fieldset',{className:'cf-org-days'},el('legend',{className:'cf-field__label',text:'Working days *'}),el('div',{className:'cf-org-days__choices'},days.map(day=>day.element)),dayError);
    const feedback = el('div',{attrs:{'aria-live':'polite'}});
    const submit = createButton({ label:submitLabel,type:'submit' });
    const form = el('form',{className:'cf-org-form',attrs:{novalidate:true}},feedback,name.element,zone.element,hours.element,dayset,el('div',{className:'cf-org-actions'},submit));
    const fields = {name,timezone:zone,working_hours_per_day:hours};
    let busy=false;
    const clearErrors=()=>{ for(const field of Object.values(fields))field.setError(null);dayError.hidden=true;dayError.textContent='';feedback.replaceChildren(); };
    function displayErrors(errors) {
        for(const [key, message] of Object.entries(errors)) {
            if(key==='working_days'){dayError.textContent=message;dayError.hidden=false;}
            else fields[key]?.setError(message);
        }
    }
    function readValues() {
        const values={name:name.control.value.trim(),timezone:zone.control.value.trim(),working_hours_per_day:Number(hours.control.value),working_days:days.flatMap((day,index)=>day.control.checked?[index]:[])};
        const errors={};
        if(!values.name || values.name.length>150)errors.name='Enter an agency name (1–150 characters).';
        if(!values.timezone || values.timezone.length>64)errors.timezone='Enter a time zone (1–64 characters).';
        if(!hours.control.value || !Number.isInteger(values.working_hours_per_day) || values.working_hours_per_day<1 || values.working_hours_per_day>24)errors.working_hours_per_day='Enter a whole number between 1 and 24.';
        if(!values.working_days.length)errors.working_days='Choose at least one working day.';
        return {values,errors};
    }
    function lock(value){
        busy=value;for(const field of Object.values(fields))field.setDisabled(value);dayset.disabled=value;setButtonLoading(submit,value);
    }
    scope.listen(form,'submit',async event=>{
        event.preventDefault();if(busy||!scope.active())return;clearErrors();
        const {values,errors}=readValues();
        if(Object.keys(errors).length){displayErrors(errors);feedback.append(createAlert({tone:'danger',message:'Check the highlighted fields.'}));return;}
        lock(true);
        try{await onSubmit(workspacePayload(values));}
        catch(error){scope.commit(()=>{const info=organizationError(error,{mutation:true,fields:[...Object.keys(fields),'working_days']});displayErrors(info.fields);feedback.replaceChildren(createAlert({tone:'danger',message:info.message}));});}
        finally{scope.commit(()=>lock(false));}
    });
    return form;
}
