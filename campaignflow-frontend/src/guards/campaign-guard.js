import { captureCampaignContext } from '../utils/campaign-data.js';
import { isWorkspaceId } from '../services/organizations.js';
export function campaignViewGuard(context){
    if(!captureCampaignContext(context.store.getState()))return {status:403};
    if(context.params.campaignId!==undefined&&!isWorkspaceId(context.params.campaignId))return {status:404};
    return true;
}
export function campaignManageGuard(context){return captureCampaignContext(context.store.getState())?.canManage?true:{status:403};}
