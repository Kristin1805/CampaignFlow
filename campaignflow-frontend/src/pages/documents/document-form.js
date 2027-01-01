import {el} from '../../utils/ui-dom.js';
import {createInput,createSelect} from '../../components/ui.js';
import {createReferencePicker} from '../../components/inputs/reference-picker.js';
import {taskApi} from '../../services/tasks.js';
import {memberLabel} from '../../utils/task-data.js';
import {DOCUMENT_CATEGORIES} from '../../utils/document-data.js';
import {options} from './document-ui.js';

export function metadataFields(access,{doc=null,owner=false,withCategory=true}={}){
    const title=createInput({label:'Title',value:doc?.title||'',name:'title',required:true,maxLength:255,placeholder:'e.g. December social media strategy'});
    const description=createInput({label:'Description',value:doc?.description||'',name:'description',type:'textarea',maxLength:20000,rows:4});
    const category=createSelect({label:'Category',name:'category',value:doc?.category||'custom',options:options(DOCUMENT_CATEGORIES)});
    const start=createInput({label:'Period start',name:'period_start',type:'date',value:doc?.period_start||''}),end=createInput({label:'Period end',name:'period_end',type:'date',value:doc?.period_end||'',max:'9999-12-30'});
    const picker=owner?createReferencePicker({access,key:'document-owner',label:'Owner',emptyLabel:doc?'Keep current owner':'Me (default)',initialId:doc?.owner.id||null,initialLabel:doc?.owner.user.email||null,loadPage:(page,signal)=>taskApi.members(access.workspaceId,page,{signal}),labelFor:r=>memberLabel(r,access.userId),accept:r=>r.role!=='guest'}):null;
    const categoryHost=el('div',{},category.element);categoryHost.hidden=!withCategory;
    const element=el('div',{className:'cf-doc-form'},title.element,description.element,categoryHost,el('div',{className:'cf-doc-grid'},start.element,end.element),picker?.element);
    function get({includeCategory=true}={}){
        if(start.control.validity.badInput||end.control.validity.badInput)throw new TypeError('Enter valid period dates.');
        const ownerId=picker?.getValue();
        if(ownerId&&ownerId!==doc?.owner.id&&!picker.isVerified())throw new TypeError('Choose a verified agency member.');
        return {title:title.control.value,description:description.control.value,period_start:start.control.value||null,period_end:end.control.value||null,...(includeCategory?{category:category.control.value}:{}),...(ownerId?{owner_id:ownerId}:{})};
    }
    return {element,get,categoryHost,disable:value=>{for(const f of [title,description,category,start,end])f.setDisabled(value);picker?.setDisabled(value);}};
}
