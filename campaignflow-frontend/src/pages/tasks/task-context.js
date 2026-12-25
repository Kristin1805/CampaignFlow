import { bindScopedAgencyPage } from '../../workspace/scoped-page.js';
import { captureTaskContext,matchesTaskContext } from '../../utils/task-data.js';
import { campaignApi } from '../../services/campaigns.js';
import { taskApi } from '../../services/tasks.js';
export function bindTaskContext(context,{manage=false}={}){
    return bindScopedAgencyPage(context,{capture:captureTaskContext,matches:matchesTaskContext,manage,feature:'Task'});
}
// The task serializer has no workspace_id. First verify the campaign in the active agency,
// then validate the task's campaign_id and id on every task read/write.
export async function verifiedTaskRoute(access,campaignId,taskId,signal){
    const campaign=await campaignApi.detail(access.workspaceId,campaignId,{signal});
    signal.throwIfAborted();if(!access.active())throw new Error('Agency access changed');
    const task=taskId?await taskApi.detail(access.workspaceId,campaign.id,taskId,{signal}):null;
    return {campaign,task};
}
