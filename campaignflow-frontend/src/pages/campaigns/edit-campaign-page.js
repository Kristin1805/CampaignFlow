import { el } from '../../utils/ui-dom.js';
import { createAlert,createButton,createSpinner } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { campaignApi } from '../../services/campaigns.js';
import { campaignError } from '../../utils/campaign-data.js';
import { bindCampaignContext } from './campaign-context.js';
import { createCampaignForm } from './campaign-form.js';
import { campaignAction,campaignLink } from './campaign-links.js';
export function mount(context){
    const access=bindCampaignContext(context,{manage:true}),id=context.params.campaignId,back=campaignLink(context,'campaign-detail',id);
    const body=el('section',{className:'cf-page-card cf-campaign-form-card'});
    context.root.replaceChildren(el('div',{className:'cf-page cf-campaign-page'},pageHeading({title:'Edit campaign',actions:campaignAction('Back to details',back)}),body));
    async function load(){
        if(!access.active())return;body.replaceChildren(createSpinner({label:'Loading campaign…'}));
        try{await access.scope.runLatest('edit-campaign',signal=>campaignApi.detail(access.workspaceId,id,{signal}),data=>{
            if(!access.active())return;
            body.replaceChildren(createCampaignForm({access,initial:data,submitLabel:'Save changes',cancel:campaignAction('Cancel',back),onSubmit:async values=>{
                if(Object.keys(values).length)await campaignApi.update(access.workspaceId,id,values,{signal:access.scope.signal});
                if(access.active())await context.navigate(back,{replace:true});
            }}));
        });}
        catch(error){if(access.active())body.replaceChildren(createAlert({tone:'danger',message:campaignError(error).message}),createButton({label:'Try again',variant:'outline',onClick:()=>void load()}));}
    }void load();
}
