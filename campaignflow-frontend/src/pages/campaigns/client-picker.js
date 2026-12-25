import { el } from '../../utils/ui-dom.js';
import { createInput,createSelect,createButton,createAlert,setButtonDisabled,setButtonLoading } from '../../components/ui.js';
import { clientApi } from '../../services/clients.js';
import { CLIENT_NAME_LIMIT,normalizeClientSearch } from '../../utils/client-data.js';
import { isWorkspaceId } from '../../services/organizations.js';

// Explicit bounded client lookup, not an all-client preload. Selected value survives paging.
export function createCampaignClientPicker({access,initialId=null,emptyLabel='No client',onNamesChanged=()=>{}}){
    const {scope,workspaceId}=access;
    if(!access.canViewClients)throw new Error('Client lookup requires client access');
    let selectedId=isWorkspaceId(initialId)?initialId:null,selectedName=null,verified=!selectedId,items=[],page=1,search='',hasNext=false,hasPrevious=false,loading=false,locked=false;
    const selection=createSelect({label:'Client',name:'client_id',options:[],hint:emptyLabel==='All clients'?'Filter by an active client, or show all campaigns.':'Choose an active client, or leave this unassigned.'});
    const searchField=createInput({label:'Find clients',name:'client_search',type:'search',maxLength:CLIENT_NAME_LIMIT*2,placeholder:'Client name'});
    const feedback=el('div',{attrs:{'aria-live':'polite'}}),pageLabel=el('span',{className:'cf-muted'});
    const find=createButton({label:'Search clients',variant:'outline',onClick:()=>void load(1,normalizeClientSearch(searchField.control.value))});
    const previous=createButton({label:'Previous clients',variant:'outline',onClick:()=>void load(page-1,search)});
    const next=createButton({label:'Next clients',variant:'outline',onClick:()=>void load(page+1,search)});
    function updateControls(){
        selection.setDisabled(locked);searchField.setDisabled(locked);setButtonDisabled(find,locked);setButtonLoading(find,loading);
        setButtonDisabled(previous,locked||loading||!hasPrevious);setButtonDisabled(next,locked||loading||!hasNext);
    }
    function renderOptions(){
        const select=selection.control;select.replaceChildren(el('option',{text:emptyLabel,attrs:{value:''}}));
        if(selectedId&&!items.some(item=>item.id===selectedId))select.append(el('option',{text:selectedName||'Selected client (unverified)',attrs:{value:selectedId}}));
        for(const item of items)select.append(el('option',{text:item.name,attrs:{value:item.id}}));
        select.value=selectedId||'';updateControls();onNamesChanged();
    }
    function setSelection(id){
        const item=items.find(row=>row.id===id);
        if(!id){selectedId=null;selectedName=null;verified=true;}
        else if(item){selectedId=item.id;selectedName=item.name;verified=true;}
        // A retained option may be selected again; never verify arbitrary IDs from the DOM.
        else if(id!==selectedId){selectedId=null;selectedName=null;verified=true;}
        selection.setError(null);renderOptions();
    }
    async function verifySelected(id){
        if(!id||verified||!access.active())return;
        try{await scope.runLatest('campaign-client-selected',signal=>clientApi.detail(workspaceId,id,{signal}),item=>{
            if(!access.active()||selectedId!==id||verified)return;
            selectedName=item.name+(item.is_archived?' (archived)':'');verified=!item.is_archived;renderOptions();
        });}
        catch{if(access.active()&&selectedId===id&&!verified){selectedName='Selected client (unavailable)';renderOptions();}}
    }
    async function load(target=1,term=''){
        if(!access.active()||locked||loading||target<1)return;
        loading=true;feedback.replaceChildren();updateControls();
        try{await scope.runLatest('campaign-client-list',signal=>clientApi.list(workspaceId,{page:target,search:term,includeArchived:false},{signal}),data=>{
            if(!access.active())return;
            items=data.rows;page=data.page;search=term;hasNext=data.hasNext;hasPrevious=data.hasPrevious;
            const selected=items.find(item=>item.id===selectedId);if(selected){selectedName=selected.name;verified=true;}
            pageLabel.textContent=`${data.count} ${data.count===1?'client':'clients'} · Page ${data.page}`;renderOptions();
        });}
        catch{if(access.active())feedback.replaceChildren(createAlert({tone:'warning',message:'Client choices could not be loaded. Search again to retry.'}));}
        finally{if(access.active()){loading=false;updateControls();void verifySelected(selectedId);}}
    }
    scope.listen(selection.control,'change',()=>setSelection(selection.control.value));
    scope.listen(searchField.control,'keydown',event=>{if(event.key==='Enter'){event.preventDefault();void load(1,normalizeClientSearch(searchField.control.value));}});
    const element=el('div',{className:'cf-campaign-client-picker'},selection.element,
        el('div',{className:'cf-campaign-client-search'},searchField.element,find),
        el('div',{className:'cf-campaign-client-pager'},pageLabel,el('div',{className:'cf-page-actions'},previous,next)),feedback);
    renderOptions();void load();
    return Object.freeze({element,getValue:()=>selectedId,isVerified:()=>verified,setError:selection.setError,setDisabled:value=>{locked=Boolean(value);updateControls();},clear:()=>setSelection(null),nameFor:id=>items.find(item=>item.id===id)?.name||(id===selectedId?selectedName:null)});
}
