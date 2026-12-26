import { captureTaskContext } from '../utils/task-data.js';
import { isWorkspaceId } from '../services/organizations.js';
export function taskViewGuard(context){
    if(!captureTaskContext(context.store.getState()))return {status:403};
    for(const key of ['campaignId','taskId'])if(context.params[key]!==undefined&&!isWorkspaceId(context.params[key]))return {status:404};
    return true;
}
export const taskManageGuard=context=>captureTaskContext(context.store.getState())?.canManage?true:{status:403};
