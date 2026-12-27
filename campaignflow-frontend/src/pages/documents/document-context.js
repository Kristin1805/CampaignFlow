import {bindScopedAgencyPage} from '../../workspace/scoped-page.js';
import {captureDocumentContext,matchesDocumentContext} from '../../utils/document-data.js';
export const bindDocumentContext=context=>bindScopedAgencyPage(context,{capture:captureDocumentContext,matches:matchesDocumentContext,feature:'Document'});
