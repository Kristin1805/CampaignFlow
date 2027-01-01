import { el } from '../../utils/ui-dom.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { campaignApi } from '../../services/campaigns.js';
import { readCampaignFilters } from '../../utils/campaign-data.js';
import { bindCampaignContext } from './campaign-context.js';
import { createCampaignForm } from './campaign-form.js';
import { campaignAction,campaignLink } from './campaign-links.js';
export function mount(context){
    const access=bindCampaignContext(context,{manage:true}),back=campaignLink(context,'campaigns');
    const form=createCampaignForm({access,initialClientId:readCampaignFilters(context.query).clientId,submitLabel:'Create campaign',cancel:campaignAction('Cancel',back),onSubmit:async values=>{
        const result=await campaignApi.create(access.workspaceId,values,{signal:access.scope.signal});
        if(access.active())await context.navigate(campaignLink(context,'campaign-detail',result.id),{replace:true});
    }});
    context.root.replaceChildren(el('div',{className:'cf-page cf-campaign-page'},pageHeading({title:'New campaign',description:'Create a draft campaign and define its objective and schedule.',actions:campaignAction('Back to campaigns',back)}),el('section',{className:'cf-page-card cf-campaign-form-card'},form)));
}
