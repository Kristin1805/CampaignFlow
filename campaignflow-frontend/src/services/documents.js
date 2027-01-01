import api from './api.js';
import {requireId} from './organizations.js';
import {documentQuery,docPageQuery,checkedDocumentPage,checkedDocument,checkedTemplate,createDocumentPayload,checkedPreview,metadataPatch,documentTransitions,checkedVersion,sectionMutation,checkedEditing} from '../utils/document-data.js';
const workspace=w=>'workspaces/'+requireId(w)+'/';
const collection=w=>workspace(w)+'documents/';
const path=(w,id)=>collection(w)+requireId(id)+'/';
export function createDocumentApi(client=api){
    const detail=async(w,id,options={})=>checkedDocument(await client.get(path(w,id),options),w,{id,detail:true});
    return Object.freeze({
        async list(w,filters={},options={}){
            const query=documentQuery(filters);
            return checkedDocumentPage(await client.get(collection(w),{...options,query}),query.page,raw=>{
                const doc=checkedDocument(raw,w,{campaignId:filters.campaignId});
                if(doc.is_archived!==query.is_archived||query.status&&doc.status!==query.status||query.category&&doc.category!==query.category)throw new TypeError('Unexpected document filter response');
                return doc;
            });
        },
        detail,
        async templates(w,page=1,options={}){
            const query={...docPageQuery(page),status:'published',is_archived:false};
            return checkedDocumentPage(await client.get(workspace(w)+'document-templates/',{...options,query}),page,raw=>checkedTemplate(raw,w));
        },
        async preview(w,input,options={}){
            const payload=createDocumentPayload('generate',input);
            return checkedPreview(await client.post(collection(w)+'generate/preview/',payload,options),w,payload);
        },
        async create(w,mode,input,options={}){
            const payload=createDocumentPayload(mode,input);
            if(mode==='generate'&&!payload.template_version_id)throw new TypeError('Preview and select a template version first');
            const doc=checkedDocument(await client.post(collection(w)+mode+'/',payload,options),w,{campaignId:payload.campaign_id,detail:true});
            if(doc.status!=='draft'||doc.is_archived||doc.title!==payload.title||mode==='generate'&&doc.template_version?.id!==payload.template_version_id||mode==='blank'&&doc.template_version!==null)throw new TypeError('Creation not confirmed');
            return doc;
        },
        async update(w,doc,values,options={}){
            checkedDocument(doc,w,{id:doc.id,detail:true});
            const patch=metadataPatch(doc,values);if(!patch)return doc;
            const updated=checkedDocument(await client.patch(path(w,doc.id),patch,options),w,{id:doc.id,campaignId:doc.campaign_id,detail:true});
            for(const [key,value] of Object.entries(patch))if(key!=='expected_revision'&&(key==='owner_id'?updated.owner.id:updated[key])!==value)throw new TypeError('Unconfirmed metadata');
            return updated;
        },
        async status(w,doc,status,options={}){
            checkedDocument(doc,w,{id:doc.id,detail:true});
            if(!documentTransitions(doc.status).includes(status))throw new TypeError('Invalid status transition');
            const result=checkedDocument(await client.post(path(w,doc.id)+'status/',{status,expected_revision:doc.revision},options),w,{id:doc.id,campaignId:doc.campaign_id,detail:true});
            if(result.status!==status)throw new TypeError('Status not confirmed');
            return result;
        },
        async lifecycle(w,doc,kind,options={}){
            checkedDocument(doc,w,{id:doc.id,detail:true});
            if(!['archive','restore','duplicate'].includes(kind))throw new TypeError('Invalid document action');
            const result=checkedDocument(await client.post(path(w,doc.id)+kind+'/',{},options),w,{id:kind==='duplicate'?undefined:doc.id,campaignId:doc.campaign_id,detail:true});
            if(kind==='duplicate'?(result.id===doc.id||result.is_archived||result.status!=='draft'):result.is_archived!==(kind==='archive'))throw new TypeError('Document action not confirmed');
            return result;
        },
        async versions(w,id,page=1,options={}){
            return checkedDocumentPage(await client.get(path(w,id)+'versions/',{...options,query:docPageQuery(page)}),page,raw=>checkedVersion(raw,id));
        },
        async section(w,doc,kind,values,options={}){
            checkedDocument(doc,w,{id:doc.id,detail:true});
            const body=sectionMutation(doc,kind,values);if(!body)return doc;
            const endpoint=path(w,doc.id)+'sections/';
            const raw=kind==='add'?await client.post(endpoint,body,options):await client.patch(endpoint+values.id+'/',body,options);
            checkedEditing(raw,doc,kind,values.id,values.value);
            // Section response is partial; fetch full current metadata/version before the next write.
            let fresh;try{fresh=await detail(w,doc.id,options);}catch{throw new TypeError('Section saved but full document could not be verified');}
            if(fresh.revision<raw.revision||fresh.campaign_id!==doc.campaign_id)throw new TypeError('Section update not confirmed');
            return fresh;
        }
    });
}
export const documentApi=createDocumentApi();
