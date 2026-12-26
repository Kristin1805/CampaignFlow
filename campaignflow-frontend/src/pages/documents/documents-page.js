import {el} from '../../utils/ui-dom.js';
import {createButton,createInput,createSelect,createEmptyState,createTable} from '../../components/ui.js';
import {createReferencePicker} from '../../components/inputs/reference-picker.js';
import {documentApi} from '../../services/documents.js';
import {campaignApi} from '../../services/campaigns.js';
import {DOCUMENT_STATUSES,DOCUMENT_CATEGORIES,readDocumentFilters,documentRouteQuery,documentLabel} from '../../utils/document-data.js';
import {campaignTimestampLabel} from '../../utils/campaign-data.js';
import {bindDocumentContext} from './document-context.js';
import {docLink,docPage,heading,card,action,link,badge,options,loading,failure,pager,period} from './document-ui.js';

export function mount(context){
    const access=bindDocumentContext(context),{scope,workspaceId,canManage}=access,filters=readDocumentFilters(context.query,canManage);
    const result=el('div',{className:'cf-doc-stack'}),search=createInput({label:'Search documents',type:'search',value:filters.search,maxLength:255,placeholder:'Title or description'}),status=createSelect({label:'Status',options:options(DOCUMENT_STATUSES,'All statuses'),value:filters.status}),category=createSelect({label:'Category',options:options(DOCUMENT_CATEGORIES,'All categories'),value:filters.category});
    const archive=canManage?createSelect({label:'Visibility',options:[{value:'active',label:'Active'},{value:'archived',label:'Archived'}],value:filters.archived?'archived':'active'}):null;
    const campaign=createReferencePicker({access,key:'document-filter-campaign',label:'Campaign',emptyLabel:'All campaigns',initialId:filters.campaignId,loadPage:(page,signal)=>campaignApi.list(workspaceId,{page},{signal}),labelFor:r=>r.name});
    if(filters.campaignId)void scope.runLatest('document-filter-campaign-label',signal=>campaignApi.detail(workspaceId,filters.campaignId,{signal}),row=>campaign.verifySelection(row)).catch(()=>{});
    // An existing URL filter is verified by the server; display its name once known.
    const go=next=>access.active()&&context.navigate(docLink(context,'documents',null,documentRouteQuery(next)));
    const form=el('form',{className:'cf-doc-form'},el('div',{className:'cf-doc-filters'},search.element,status.element,category.element,archive?.element),campaign.element,el('div',{className:'cf-page-actions'},createButton({label:'Apply filters',type:'submit'}),createButton({label:'Clear',variant:'ghost',onClick:()=>go({})})));
    scope.listen(form,'submit',e=>{e.preventDefault();void go({search:Array.from(search.control.value.trim()).slice(0,255).join(''),status:status.control.value,category:category.control.value,campaignId:campaign.getValue(),archived:archive?.control.value==='archived',page:1});});
    const createHref=docLink(context,'document-new',null,filters.campaignId?{campaign_id:filters.campaignId}:{});
    context.root.replaceChildren(docPage(heading('Documents','Manage campaign briefs, strategies and other agency documents.',action('New document',createHref,'primary')),card(form,result)));
    async function load(){
        if(!access.active())return;loading(result,'Loading documents…');
        try{await scope.runLatest('documents-list',signal=>documentApi.list(workspaceId,filters,{signal}),data=>{
            if(!access.active())return;
            const table=data.rows.length?createTable({caption:'Agency documents',rows:data.rows,columns:[
                {label:'Document',rowHeader:true,render:r=>link(r.title,docLink(context,'document-editor',r.id))},
                {label:'Campaign',render:r=>link(r.campaign_name,context.link('campaign-detail',{params:{campaignId:r.campaign_id}}))},
                {label:'Category',render:r=>documentLabel(r.category)},
                {label:'Status',render:r=>badge(r.status)},
                {label:'Owner',render:r=>r.owner.user.email||documentLabel(r.owner.role)},
                {label:'Period',render:period},
                {label:'Updated',render:r=>campaignTimestampLabel(r.updated_at,access.timezone)}
            ]}):createEmptyState({title:'No documents found',message:filters.archived?'There are no matching archived documents.':'Create a document or change your filters.',action:!filters.archived&&action('New document',createHref,'primary')});
            result.replaceChildren(table,pager(data,page=>go({...filters,page})));
        });}catch(error){if(access.active())failure(result,error,load,filters.page>1&&createButton({label:'First page',variant:'outline',onClick:()=>go({...filters,page:1})}));}
    }
    void load();
}
