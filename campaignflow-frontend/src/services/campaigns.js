import api from './api.js';
import { requireId } from './organizations.js';
import { CAMPAIGN_STATUSES, campaignApiQuery, campaignPayload, checkedCampaign, checkedCampaignPage } from '../utils/campaign-data.js';
const collection=workspaceId=>'workspaces/'+requireId(workspaceId)+'/campaigns/';
const detail=(workspaceId,campaignId)=>collection(workspaceId)+requireId(campaignId)+'/';

export function createCampaignApi(client=api){
    return Object.freeze({
        async list(workspaceId,filters={},options={}){
            const query=campaignApiQuery(filters);
            return checkedCampaignPage(await client.get(collection(workspaceId),{...options,query}),workspaceId,filters);
        },
        async detail(workspaceId,campaignId,options={}){return checkedCampaign(await client.get(detail(workspaceId,campaignId),options),workspaceId,campaignId);},
        async create(workspaceId,values,options={}){
            const result=checkedCampaign(await client.post(collection(workspaceId),campaignPayload(values),options),workspaceId);
            if(result.status!=='draft')throw new TypeError('Unexpected new campaign status');return result;
        },
        async update(workspaceId,campaignId,values,options={}){
            return checkedCampaign(await client.patch(detail(workspaceId,campaignId),campaignPayload(values,{partial:true}),options),workspaceId,campaignId);
        },
        async changeStatus(workspaceId,campaignId,status,options={}){
            if(!CAMPAIGN_STATUSES.includes(status))throw new TypeError('Invalid campaign status');
            const result=checkedCampaign(await client.patch(detail(workspaceId,campaignId)+'status/',{status},options),workspaceId,campaignId);
            if(result.status!==status)throw new TypeError('Campaign status change was not confirmed');return result;
        },
        async archive(workspaceId,campaignId,options={}){
            if(await client.delete(detail(workspaceId,campaignId),options)!==null)throw new TypeError('Unexpected campaign archive response');
        }
    });
}
export const campaignApi=createCampaignApi();
