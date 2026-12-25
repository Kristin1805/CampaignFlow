import { el } from '../../utils/ui-dom.js';
import { createBadge,createButton,createInput,createEmptyState,createTable } from '../../components/ui.js';
import { campaignApi } from '../../services/campaigns.js';
import { campaignStatusLabel,campaignStatusTone,readCampaignFilters,campaignFilterQuery } from '../../utils/campaign-data.js';
import { bindTaskContext } from './task-context.js';
import { taskLink,taskAction,taskAnchor,taskCard,taskHeading,taskPage,taskPager,renderFailure,renderLoading } from './task-ui.js';

export function mount(context){
    const access=bindTaskContext(context),{scope,workspaceId}=access;
    const {page,search}=readCampaignFilters(context.query);
    const field=createInput({label:'Search campaigns',name:'search',type:'search',value:search,maxLength:510,placeholder:'Campaign name'});
    const result=el('div',{className:'cf-task-results'});
    const go=(next,term=search)=>context.navigate(taskLink(context,'tasks',null,null,campaignFilterQuery({page:next,search:term})));
    const form=el('form',{className:'cf-task-inline-form'},field.element,el('div',{className:'cf-page-actions'},createButton({label:'Search',type:'submit'}),createButton({label:'Clear',variant:'ghost',onClick:()=>{field.control.value='';void go(1,'');}})));
    scope.listen(form,'submit',event=>{event.preventDefault();if(access.active())void go(1,field.control.value);});
    function render(data){
        if(!access.active())return;
        result.replaceChildren(data.rows.length?createTable({caption:'Campaigns with task access',rows:data.rows,columns:[
            {label:'Campaign',rowHeader:true,render:row=>taskAnchor(row.name,taskLink(context,'campaign-tasks',row.id))},
            {label:'Status',render:row=>createBadge({label:campaignStatusLabel(row.status),tone:campaignStatusTone(row.status)})},
            {label:'Actions',render:row=>taskAction('View tasks',taskLink(context,'campaign-tasks',row.id))}
        ]}):createEmptyState({title:search?'No matching campaigns':'No campaigns yet',message:search?'Try another campaign name.':'Create a campaign before adding tasks.',action:access.canManage&&!search&&taskAction('New campaign',context.link('campaign-new'),'primary')}),taskPager(data,go,'Campaign pages'));
    }
    async function load(){renderLoading(result,'Loading campaigns…');try{await scope.runLatest('task-campaigns',signal=>campaignApi.list(workspaceId,{page,search},{signal}),render);}
        catch(error){if(access.active())renderFailure(result,error,load,page>1&&createButton({label:'First page',onClick:()=>void go(1)}));}}
    context.root.replaceChildren(taskPage(taskHeading('Tasks','Choose a campaign to manage its tasks.'),taskCard(form,result)));void load();
}
