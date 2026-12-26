import { el } from '../../utils/ui-dom.js';
import { readCampaignFilters,campaignFilterQuery } from '../../utils/campaign-data.js';
export function campaignLink(context,name,campaignId,filters=readCampaignFilters(context.query)){
    return context.link(name,{params:campaignId?{campaignId}:{},query:campaignFilterQuery(filters)});
}
export function campaignAction(label,href,variant='outline'){return el('a',{className:'cf-button cf-button--'+variant,text:label,attrs:{href}});}
