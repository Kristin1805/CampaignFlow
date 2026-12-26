import {captureDocumentContext} from '../utils/document-data.js';
import {isWorkspaceId} from '../services/organizations.js';
export function documentViewGuard(context){
    if(!captureDocumentContext(context.store.getState()))return {status:403};
    if(context.params.documentId!==undefined&&!isWorkspaceId(context.params.documentId))return {status:404};
    return true;
}
