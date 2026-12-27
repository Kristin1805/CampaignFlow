import api from './api.js';
import {requireId} from './organizations.js';
import {checkedDocument,checkedDocumentPage,sectionId,docPageQuery} from '../utils/document-data.js';
import {emptyRichText,validateRichText} from '../utils/rich-text.js';

const path=(w,id)=>'workspaces/'+requireId(w)+'/documents/'+requireId(id)+'/';
function canonical(value){if(Array.isArray(value))return value.map(canonical);if(value&&typeof value==='object')return Object.fromEntries(Object.keys(value).sort().map(k=>[k,canonical(value[k])]));return value;}
export const sameData=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
const version=doc=>({expected_revision:doc.revision,expected_updated_at:doc.updated_at});
function acknowledge(w,doc,raw,structure,sections){
    if(raw?.document_id!==doc.id||typeof raw.changed!=='boolean'||raw.revision!==doc.revision+(raw.changed?1:0)||!sameData(raw.structure_snapshot,structure)||!sameData(raw.content,{...doc.content,sections}))throw new TypeError('Unexpected document save response');
    return checkedDocument({...doc,revision:raw.revision,updated_at:raw.updated_at,actions:raw.actions,structure_snapshot:raw.structure_snapshot,content:raw.content},w,{id:doc.id,campaignId:doc.campaign_id,detail:true});
}
export function createDocumentEditorApi(client=api){
    return Object.freeze({
        async addBody(w,doc,id,options={}){
            checkedDocument(doc,w,{id:doc.id,detail:true});
            if(!doc.actions.can_edit_structure||doc.is_archived||doc.status==='completed'||!sectionId(id)||Object.hasOwn(doc.content.sections,id)||doc.structure_snapshot.sections.length>=100)throw new TypeError('Cannot add document body');
            const definition={id,title:'Document body',type:'rich_text',required:false};
            const raw=await client.post(path(w,doc.id)+'sections/',{...version(doc),definition},options);
            return acknowledge(w,doc,raw,{...doc.structure_snapshot,sections:[...doc.structure_snapshot.sections,definition]},{...doc.content.sections,[id]:emptyRichText()});
        },
        async save(w,doc,changes,options={}){
            checkedDocument(doc,w,{id:doc.id,detail:true});
            if(!doc.actions.can_edit_content||doc.is_archived||doc.status==='completed'||!Object.keys(changes).length)throw new TypeError('Cannot edit this document');
            for(const [id,value] of Object.entries(changes)){
                const s=doc.structure_snapshot.sections.find(s=>s.id===id);
                if(s?.type==='rich_text')validateRichText(value);
                else if(s?.type==='plain_text'){if(typeof value!=='string'||Array.from(value).length>10000)throw new TypeError('Plain text exceeds 10,000 characters');}
                else throw new TypeError('Unsupported section update');
            }
            const raw=await client.post(path(w,doc.id)+'autosave/',{...version(doc),sections:changes},options);
            return acknowledge(w,doc,raw,doc.structure_snapshot,{...doc.content.sections,...changes});
        },
        async tables(w,doc,options={}){
            const raw=await client.get(path(w,doc.id)+'tables/',options);
            const sections=doc.structure_snapshot.sections.filter(s=>s.type==='table');
            if(!Array.isArray(raw)||raw.length!==sections.length||new Set(raw.map(t=>t?.section_id)).size!==raw.length)throw new TypeError('Invalid document tables');
            return raw.map(t=>{
                requireId(t.id);
                if(!sections.some(s=>s.id===t.section_id)||!Array.isArray(t.columns)||t.columns.length>100||t.columns.some(c=>!sectionId(c?.id)||typeof c.title!=='string'&&typeof c.label!=='string')||new Set(t.columns.map(c=>c.id)).size!==t.columns.length)throw new TypeError('Invalid document table');
                return t;
            });
        },
        async rows(w,doc,table,page=1,options={}){
            if(!doc.structure_snapshot.sections.some(s=>s.type==='table'&&s.id===table.section_id))throw new TypeError('Invalid table scope');
            return checkedDocumentPage(await client.get(path(w,doc.id)+'tables/'+requireId(table.id)+'/rows/',{...options,query:docPageQuery(page)}),page,r=>{
                requireId(r.id);if(!r.values||typeof r.values!=='object'||Array.isArray(r.values))throw new TypeError('Invalid table row');return r;
            });
        }
    });
}
export const documentEditorApi=createDocumentEditorApi();
