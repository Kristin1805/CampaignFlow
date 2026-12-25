import { el } from '../../utils/ui-dom.js';
import { createAlert,createButton,createInput,createEmptyState,createTable } from '../../components/ui.js';
import { readTaskQuery,taskStatusLabel,memberLabel,taskError } from '../../utils/task-data.js';
import { inlineTaskChange,persistInlineTaskChange,needsInlineRefresh } from '../../utils/task-inline-data.js';
import { taskApi } from '../../services/tasks.js';
import { bindTaskContext,verifiedTaskRoute } from './task-context.js';
import { taskLink,taskAction,taskAnchor,taskCard,taskHeading,taskPage,taskPager,renderFailure,renderLoading,confirmTask } from './task-ui.js';
import { createInlineTaskEditor,createInlineTaskCell } from './inline-task-editor.js';

export function mount(context){
    const access=bindTaskContext(context),{scope,workspaceId}=access,campaignId=context.params.campaignId,{page,skill}=readTaskQuery(context.query);
    const heading=el('div'),result=el('div',{className:'cf-task-results'}),feedback=el('div',{className:'cf-task-inline-feedback',attrs:{'aria-live':'polite'}}),body=taskCard(result);
    const go=(next,term=skill)=>context.navigate(taskLink(context,'campaign-tasks',campaignId,null,{...(next>1?{page:String(next)}:{}),...(term.trim()?{skill:Array.from(term.trim()).slice(0,100).join('')}: {})}));
    const filter=createInput({label:'Required skill code',name:'skill',value:skill,maxLength:100,placeholder:'e.g. design',hint:'Exact skill code; leave blank for all tasks.'});
    const form=el('form',{className:'cf-task-inline-form'},filter.element,el('div',{className:'cf-page-actions'},createButton({label:'Apply filter',type:'submit'}),createButton({label:'Clear',variant:'ghost',onClick:()=>{filter.control.value='';void go(1,'');}})));
    scope.listen(form,'submit',event=>{event.preventDefault();if(access.active())void go(1,filter.control.value);});

    const members=new Map(),controls=new Map(),anchors=new Map();
    let data=null,busy=false,blocked=false;
    const locked=()=>busy||blocked||!data;
    const editor=createInlineTaskEditor({access,members,onSave:save,isLocked:locked});
    const key=(id,field)=>id+':'+field;
    function register(control,id,field){controls.set(key(id,field),control);control.disabled=locked();}
    function setControls(){for(const control of controls.values())control.disabled=locked();}
    function focusCell(id,field){const control=controls.get(key(id,field)),target=control&&!control.disabled?control:anchors.get(id);if(target?.isConnected)target.focus({preventScroll:true});}
    function showFeedback(message,tone='success',refresh=false){
        feedback.replaceChildren(createAlert({tone,message}));
        if(refresh)feedback.append(el('div',{className:'cf-page-actions'},createButton({label:'Refresh tasks',variant:'outline',onClick:()=>void load()})));
    }
    function render(){
        if(!access.active()||!data)return;
        editor.close({restoreFocus:false});
        const scroll=result.querySelector('.cf-table-region')?.scrollLeft||0;
        controls.clear();anchors.clear();
        const cell=(row,field)=>createInlineTaskCell({row,field,access,members,editor,onSave:save,register});
        result.replaceChildren(data.rows.length?createTable({caption:'Campaign tasks',rows:data.rows,columns:[
            {label:'Task',rowHeader:true,render:row=>{const anchor=taskAnchor(row.title,taskLink(context,'task-detail',campaignId,row.id));anchors.set(row.id,anchor);return el('div',{className:'cf-task-name'},anchor,row.required_skill_code&&el('span',{className:'cf-muted',text:row.required_skill_code}));}},
            {label:'Status',render:row=>cell(row,'status')},
            {label:'Priority',render:row=>cell(row,'priority')},
            {label:'Assignee',render:row=>cell(row,'assignee_id')},
            {label:'Due',render:row=>cell(row,'due_at')},
            {label:'Estimated (h)',render:row=>cell(row,'estimated_hours')},
            {label:'Actual (h)',render:row=>cell(row,'actual_hours')}
        ]}):createEmptyState({title:skill?'No matching tasks':'No tasks yet',message:skill?'Clear the skill filter to see other tasks.':'Add tasks to organize campaign work.',action:access.canManage&&!skill&&taskAction('New task',taskLink(context,'task-new',campaignId), 'primary')}),taskPager(data,go,'Task pages'));
        const region=result.querySelector('.cf-table-region');if(region)region.scrollLeft=scroll;
    }
    async function save(id,field,raw,{memberText}={}){
        if(!access.active()||locked())return;
        const row=data.rows.find(task=>task.id===id);if(!row)return;
        let change;
        try{change=inlineTaskChange(access,row,field,raw);}catch{showFeedback('This change is not permitted or the value is invalid.','danger');focusCell(id,field);return;}
        if(!change){focusCell(id,field);return;}
        busy=true;editor.close({restoreFocus:false});setControls();
        try{
            if(change.confirm&&!await confirmTask(access,{title:'Change task status?',message:'Change '+taskStatusLabel(row.status)+' to '+taskStatusLabel(change.value)+'? This status is terminal.',confirmLabel:'Change status',danger:change.value==='cancelled'}))return;
            if(!access.active())return;
            showFeedback('Saving '+row.title+'…','info');
            const saved=await persistInlineTaskChange(taskApi,workspaceId,campaignId,row,change,{signal:scope.signal});
            if(!access.active())return;
            if(field==='assignee_id'&&saved.assignee_id&&typeof memberText==='string'&&memberText)members.set(saved.assignee_id,memberText);
            // Use only server-confirmed values. Keep the current page, ordering and filter.
            data={...data,rows:data.rows.map(task=>task.id===id?saved:task)};
            render();
            showFeedback('Task updated.');
        }catch(error){
            if(!access.active())return;
            const info=taskError(error,{mutation:true});blocked=needsInlineRefresh(error,info);
            // Do not display a speculative change or automatically retry an uncertain write.
            showFeedback(info.fields[field]||info.message,'danger',blocked);
        }finally{
            busy=false;if(access.active()){setControls();if(!blocked)focusCell(id,field);}
        }
    }
    async function load(){
        if(!access.active()||busy)return;
        editor.close({restoreFocus:false});blocked=false;data=null;members.clear();controls.clear();anchors.clear();feedback.replaceChildren();
        heading.replaceChildren(taskHeading('Campaign tasks',null,taskAction('All campaigns',taskLink(context,'tasks'))));body.replaceChildren(result);renderLoading(result,'Loading tasks…');
        try{await scope.runLatest('task-list',async signal=>{
            const {campaign}=await verifiedTaskRoute(access,campaignId,null,signal);
            const tasks=await taskApi.list(workspaceId,campaignId,{page,skill},{signal});
            // Only one bounded member page for the visible list; fetch further pages on demand in the picker.
            let directory=null;
            if(access.role!=='guest'&&tasks.rows.some(row=>row.assignee_id)){
                try{directory=await taskApi.members(workspaceId,1,{signal});}catch{signal.throwIfAborted();}
            }
            return {campaign,tasks,directory};
        },({campaign,tasks,directory})=>{
            if(!access.active())return;
            heading.replaceChildren(taskHeading('Tasks',campaign.name,[taskAction('All campaigns',taskLink(context,'tasks')),taskAction('Campaign details',context.link('campaign-detail',{params:{campaignId}})),access.canManage&&taskAction('New task',taskLink(context,'task-new',campaignId),'primary')]));
            directory?.rows.forEach(row=>members.set(row.id,memberLabel(row,access.userId)));
            body.replaceChildren(form,feedback,result);data=tasks;render();
        });}catch(error){if(access.active())renderFailure(result,error,load,page>1&&createButton({label:'First page',onClick:()=>void go(1)}));}
    }
    context.root.replaceChildren(taskPage(heading,body));void load();
}
