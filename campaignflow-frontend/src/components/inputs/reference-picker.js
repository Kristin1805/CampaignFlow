import { el } from '../../utils/ui-dom.js';
import { createAlert,createButton,createSelect,setButtonDisabled,setButtonLoading } from '../ui.js';

// Bounded reference lookup. Retain the current value between pages; only choices from
// verified responses may become new selections. Never fetch the complete directory.
export function createReferencePicker({access,key,label,emptyLabel,hint,loadPage,labelFor,accept=()=>true,initialId=null,initialLabel=null}){
    const {scope}=access;
    let selected=initialId,selectedLabel=initialLabel,verified=false,items=[],page=1,hasNext=false,hasPrevious=false,busy=false,locked=false;
    const field=createSelect({label,name:key,options:[],hint});
    const message=el('div',{attrs:{'aria-live':'polite'}}),summary=el('span',{className:'cf-muted'});
    const previous=createButton({label:'Previous '+label.toLowerCase()+' page',variant:'outline',onClick:()=>void load(page-1)});
    const next=createButton({label:'Next '+label.toLowerCase()+' page',variant:'outline',onClick:()=>void load(page+1)});
    const retry=createButton({label:'Reload '+label.toLowerCase()+' choices',variant:'ghost',onClick:()=>void load(page)});
    function controls(){field.setDisabled(locked||busy);setButtonDisabled(previous,locked||busy||!hasPrevious);setButtonDisabled(next,locked||busy||!hasNext);setButtonDisabled(retry,locked);setButtonLoading(retry,busy);}
    function render(){
        const control=field.control;control.replaceChildren(el('option',{text:emptyLabel,attrs:{value:''}}));
        if(selected&&!items.some(row=>row.id===selected))control.append(el('option',{text:selectedLabel||'Current selection · '+selected,attrs:{value:selected}}));
        for(const row of items)control.append(el('option',{text:labelFor(row),attrs:{value:row.id}}));
        control.value=selected||'';controls();
    }
    function select(id){
        const row=items.find(item=>item.id===id);
        if(!id){selected=null;selectedLabel=null;verified=true;}
        else if(row){selected=row.id;selectedLabel=labelFor(row);verified=true;}
        else if(id!==selected){selected=null;selectedLabel=null;verified=false;}
        field.setError(null);render();
    }
    async function load(target){
        if(!access.active()||busy||locked||target<1)return;
        busy=true;message.replaceChildren();controls();
        try{await scope.runLatest('reference-'+key,signal=>loadPage(target,signal),data=>{
            if(!access.active())return;items=data.rows.filter(accept);page=data.page;hasNext=data.hasNext;hasPrevious=data.hasPrevious;
            const row=items.find(item=>item.id===selected);if(row){selectedLabel=labelFor(row);verified=true;}
            summary.textContent='Page '+page+(items.length===0?' · No eligible choices on this page':'');render();
        });}catch{if(access.active())message.replaceChildren(createAlert({tone:'warning',message:'Choices could not be loaded. Reload to try again.'}));}
        finally{if(access.active()){busy=false;controls();}}
    }
    scope.listen(field.control,'change',()=>select(field.control.value));
    const element=el('div',{className:'cf-reference-picker'},field.element,el('div',{className:'cf-reference-picker__pager'},summary,el('div',{className:'cf-page-actions'},previous,next,retry)),message);
    render();void load(1);
    return {element,verifySelection:row=>{if(access.active()&&row?.id===selected&&accept(row)){selectedLabel=labelFor(row);verified=true;render();}},getValue:()=>selected,getSelectedLabel:()=>selectedLabel,isVerified:()=>selected===null||verified,setError:field.setError,setDisabled:value=>{locked=Boolean(value);controls();}};
}
