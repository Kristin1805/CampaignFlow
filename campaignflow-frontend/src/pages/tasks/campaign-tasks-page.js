import { el } from '../../utils/ui-dom.js';
import { createBadge,createButton,createInput,createEmptyState,createTable } from '../../components/ui.js';
import { campaignTimestampLabel } from '../../utils/campaign-data.js';
import { readTaskQuery,taskStatusLabel,taskStatusTone,priorityLabel,priorityTone,memberLabel } from '../../utils/task-data.js';
import { taskApi } from '../../services/tasks.js';
import { bindTaskContext,verifiedTaskRoute } from './task-context.js';
import { taskLink,taskAction,taskAnchor,taskCard,taskHeading,taskPage,taskPager,renderFailure,renderLoading } from './task-ui.js';

export function mount(context){
    const access=bindTaskContext(context),{scope,workspaceId}=access,campaignId=context.params.campaignId,{page,skill}=readTaskQuery(context.query);
    const heading=el('div'),result=el('div',{className:'cf-task-results'}),body=taskCard(result);
    const go=(next,term=skill)=>context.navigate(taskLink(context,'campaign-tasks',campaignId,null,{...(next>1?{page:String(next)}:{}),...(term.trim()?{skill:Array.from(term.trim()).slice(0,100).join('')}: {})}));
    const filter=createInput({label:'Required skill code',name:'skill',value:skill,maxLength:100,placeholder:'e.g. design',hint:'Exact skill code; leave blank for all tasks.'});
    const form=el('form',{className:'cf-task-inline-form'},filter.element,el('div',{className:'cf-page-actions'},createButton({label:'Apply filter',type:'submit'}),createButton({label:'Clear',variant:'ghost',onClick:()=>{filter.control.value='';void go(1,'');}})));
    scope.listen(form,'submit',event=>{event.preventDefault();if(access.active())void go(1,filter.control.value);});
    let members=new Map(),data=null;
    function render(){
        if(!access.active()||!data)return;
        result.replaceChildren(data.rows.length?createTable({caption:'Campaign tasks',rows:data.rows,columns:[
            {label:'Task',rowHeader:true,render:row=>el('div',{className:'cf-task-name'},taskAnchor(row.title,taskLink(context,'task-detail',campaignId,row.id)),row.required_skill_code&&el('span',{className:'cf-muted',text:row.required_skill_code}))},
            {label:'Status',render:row=>createBadge({label:taskStatusLabel(row.status),tone:taskStatusTone(row.status)})},
            {label:'Priority',render:row=>createBadge({label:priorityLabel(row.priority),tone:priorityTone(row.priority)})},
            {label:'Assignee',render:row=>row.assignee_id?(members.get(row.assignee_id)||'Member · '+row.assignee_id):'Unassigned'},
            {label:'Due',render:row=>campaignTimestampLabel(row.due_at,access.timezone)},
            {label:'Estimated (h)',key:'estimated_hours'},{label:'Actual (h)',key:'actual_hours'}
        ]}):createEmptyState({title:skill?'No matching tasks':'No tasks yet',message:skill?'Clear the skill filter to see other tasks.':'Add tasks to organize campaign work.',action:access.canManage&&!skill&&taskAction('New task',taskLink(context,'task-new',campaignId), 'primary')}),taskPager(data,go,'Task pages'));
    }
    async function load(){
        heading.replaceChildren(taskHeading('Campaign tasks',null,taskAction('All campaigns',taskLink(context,'tasks'))));data=null;members=new Map();body.replaceChildren(result);renderLoading(result,'Loading tasks…');
        try{await scope.runLatest('task-list',async signal=>{
            const {campaign}=await verifiedTaskRoute(access,campaignId,null,signal);
            const tasks=await taskApi.list(workspaceId,campaignId,{page,skill},{signal});return {campaign,tasks};
        },({campaign,tasks})=>{
            if(!access.active())return;
            heading.replaceChildren(taskHeading('Tasks',campaign.name,[taskAction('All campaigns',taskLink(context,'tasks')),taskAction('Campaign details',context.link('campaign-detail',{params:{campaignId}})),access.canManage&&taskAction('New task',taskLink(context,'task-new',campaignId),'primary')]));
            body.replaceChildren(form,result);data=tasks;render();
            // One bounded directory page, not one member request per table row.
            if(access.role!=='guest'&&data.rows.some(row=>row.assignee_id))void scope.runLatest('task-list-members',signal=>taskApi.members(workspaceId,1,{signal}),directory=>{if(access.active()){members=new Map(directory.rows.map(row=>[row.id,memberLabel(row,access.userId)]));render();}}).catch(()=>{});
        });}catch(error){if(access.active())renderFailure(result,error,load,page>1&&createButton({label:'First page',onClick:()=>void go(1)}));}
    }
    context.root.replaceChildren(taskPage(heading,body));void load();
}
