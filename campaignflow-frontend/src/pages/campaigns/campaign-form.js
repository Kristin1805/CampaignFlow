import { el } from '../../utils/ui-dom.js';
import { createAlert,createButton,createInput,setButtonDisabled,setButtonLoading } from '../../components/ui.js';
import { CAMPAIGN_NAME_LIMIT,utcInputValue,validateCampaignForm,campaignPayload,campaignPatch,campaignError } from '../../utils/campaign-data.js';
import { createCampaignClientPicker } from './client-picker.js';

export function createCampaignForm({access,initial=null,initialClientId=null,submitLabel,cancel,onSubmit}){
    const {scope,timezone}=access;
    const data=initial||{};
    const name=createInput({label:'Campaign name',name:'name',required:true,value:data.name||'',maxLength:CAMPAIGN_NAME_LIMIT*2,placeholder:'e.g. Summer brand launch'});
    const picker=createCampaignClientPicker({access,initialId:initial?initial.client_id:initialClientId});
    const description=createInput({label:'Description',name:'description',type:'textarea',rows:5,value:data.description||''});
    const goal=createInput({label:'Goal',name:'goal',type:'textarea',rows:4,value:data.goal||''});
    const starts=createInput({label:'Start date',name:'starts_on',type:'date',value:data.starts_on||'',hint:timezone?'Agency calendar: '+timezone:null});
    const ends=createInput({label:'End date',name:'ends_on',type:'date',value:data.ends_on||''});
    const launch=createInput({label:'Launch date and time (UTC)',name:'launch_at',type:'datetime-local',step:1,value:utcInputValue(data.launch_at),hint:'Enter UTC time. Campaign dates are validated in the agency time zone.'});
    const budget=createInput({label:'Total budget',name:'budget_total',value:data.budget_total??'',maxLength:32,placeholder:'0.00',hint:'Non-negative amount, up to 2 decimal places. Currency is not configured in the API.'});budget.control.inputMode='decimal';
    const fields={name,client_id:picker,description,goal,starts_on:starts,ends_on:ends,launch_at:launch,budget_total:budget};
    const feedback=el('div',{attrs:{'aria-live':'polite'}}),submit=createButton({label:submitLabel,type:'submit'});
    const form=el('form',{className:'cf-campaign-form',attrs:{novalidate:true}},feedback,name.element,picker.element,description.element,goal.element,
        el('div',{className:'cf-campaign-form-grid'},starts.element,ends.element,launch.element,budget.element),el('div',{className:'cf-page-actions'},submit,cancel));
    let busy=false,blocked=false;
    function lock(value){busy=value;for(const field of Object.values(fields))field.setDisabled(value||blocked);setButtonDisabled(submit,blocked);setButtonLoading(submit,value);}
    scope.listen(form,'submit',async event=>{
        event.preventDefault();if(!access.active()||busy||blocked)return;
        feedback.replaceChildren();for(const field of Object.values(fields))field.setError(null);
        const raw={name:name.control.value,client_id:picker.getValue(),description:description.control.value,goal:goal.control.value,starts_on:starts.control.value,ends_on:ends.control.value,launch_at:launch.control.value,budget_total:budget.control.value};
        const {values,fields:errors}=validateCampaignForm(raw,{timezone});
        // Existing client may be retained unchanged even if the lookup failed. Never introduce an unverified client.
        if(raw.client_id&&(!initial||raw.client_id!==initial.client_id)&&!picker.isVerified())errors.client_id='Select an active client from the verified agency list.';
        if(starts.control.validity.badInput)errors.starts_on='Enter a valid start date.';
        if(ends.control.validity.badInput)errors.ends_on='Enter a valid end date.';
        if(launch.control.validity.badInput)errors.launch_at='Enter a valid UTC launch date and time.';
        if(Object.keys(errors).length){for(const [key,message] of Object.entries(errors))fields[key]?.setError(message);feedback.replaceChildren(createAlert({tone:'danger',message:'Check the highlighted fields.'}));return;}
        lock(true);
        try{await onSubmit(initial?campaignPatch(initial,values):campaignPayload(values));}
        catch(error){
            if(!access.active())return;const info=campaignError(error,{mutation:true});
            blocked=info.uncertain||error?.status===403||error?.status===404;
            for(const [key,message] of Object.entries(info.fields))fields[key]?.setError(message);
            feedback.replaceChildren(createAlert({tone:'danger',message:info.message}),blocked&&el('p',{className:'cf-muted',text:'Return to campaign details or the list to verify the current state before retrying.'}));
        }finally{if(access.active())lock(false);}
    });return form;
}
