import { bindScopedAgencyPage } from '../../workspace/scoped-page.js';
import { captureCampaignContext,matchesCampaignContext } from '../../utils/campaign-data.js';
export function bindCampaignContext(context,{manage=false}={}){
    return bindScopedAgencyPage(context,{capture:captureCampaignContext,matches:matchesCampaignContext,manage,feature:'Campaign'});
}
