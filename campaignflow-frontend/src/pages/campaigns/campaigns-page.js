import { el } from '../../utils/ui-dom.js';
import { createAlert,createBadge,createButton,createEmptyState,createInput,createSelect,createSpinner,createTable } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { campaignApi } from '../../services/campaigns.js';
import { CAMPAIGN_STATUSES,CAMPAIGN_NAME_LIMIT,campaignStatusLabel,campaignStatusTone,campaignBudgetLabel,campaignError,readCampaignFilters } from '../../utils/campaign-data.js';
import { bindCampaignContext } from './campaign-context.js';
import { campaignAction,campaignLink } from './campaign-links.js';
import { createCampaignClientPicker } from './client-picker.js';

const orderingOptions=[['-created_at','Newest first'],['created_at','Oldest first'],['name','Name A–Z'],['-name','Name Z–A'],['starts_on','Start date ascending'],['-starts_on','Start date descending'],['launch_at','Launch earliest'],['-launch_at','Launch latest']].map(([value,label])=>({value,label}));
export function mount(context){
    const {root,navigate}=context;
    const access=bindCampaignContext(context),{scope,workspaceId,canManage,canViewClients}=access;
    const filters=readCampaignFilters(context.query);
    const results=el('div',{className:'cf-campaign-results'}),summary=el('p',{className:'cf-muted',attrs:{'aria-live':'polite'}});
    const search=createInput({label:'Search campaigns',name:'search',type:'search',value:filters.search,maxLength:CAMPAIGN_NAME_LIMIT*2,placeholder:'Campaign name'});
    const status=createSelect({label:'Status',name:'status',value:filters.status,options:[{value:'',label:'All statuses'},...CAMPAIGN_STATUSES.map(value=>({value,label:campaignStatusLabel(value)}))]});
    const ordering=createSelect({label:'Sort by',name:'ordering',value:filters.ordering,options:orderingOptions});
    let picker=null,lastPage=null,clientFilter=filters.clientId;
    const go=next=>{if(access.active())return navigate(campaignLink(context,'campaigns',null,next));};
    function reset(){
        if(!access.active())return;
        search.control.value='';status.control.value='';ordering.control.value='-created_at';picker?.clear();clientFilter=null;
        return go({search:'',status:'',clientId:null,ordering:'-created_at',page:1});
    }
    if(canViewClients)picker=createCampaignClientPicker({access,initialId:filters.clientId,emptyLabel:'All clients',onNamesChanged:()=>{if(picker&&lastPage&&access.active())render(lastPage);}});
    const form=el('form',{className:'cf-campaign-filters'},el('div',{className:'cf-campaign-filter-grid'},search.element,status.element,ordering.element),
        picker?.element|| (clientFilter&&el('p',{className:'cf-muted',text:'Filtered by client.'})),
        el('div',{className:'cf-page-actions'},createButton({label:'Apply filters',type:'submit'}),createButton({label:'Clear',variant:'ghost',onClick:()=>void reset()})));
    scope.listen(form,'submit',event=>{event.preventDefault();void go({search:search.control.value,status:status.control.value,clientId:picker?picker.getValue():clientFilter,ordering:ordering.control.value,page:1});});
    function render(data){
        if(!access.active())return;lastPage=data;summary.textContent=`${data.count} ${data.count===1?'campaign':'campaigns'} · Page ${data.page}`;
        const pager=el('nav',{className:'cf-campaign-pager',attrs:{'aria-label':'Campaign pages'}},
            createButton({label:'Previous',variant:'outline',disabled:!data.hasPrevious,onClick:()=>void go({...filters,page:data.page-1})}),
            createButton({label:'Next',variant:'outline',disabled:!data.hasNext,onClick:()=>void go({...filters,page:data.page+1})}));
        if(!data.rows.length){
            const filtered=Boolean(filters.search||filters.status||filters.clientId||filters.page>1);
            results.replaceChildren(createEmptyState({title:filtered?'No matching campaigns':'No campaigns yet',message:filtered?'Clear or adjust your filters.':'Campaigns created in your agency will appear here.',action:filtered?createButton({label:'Clear filters',variant:'outline',onClick:()=>void reset()}):null}),pager);return;
        }
        const table=createTable({caption:'Agency campaigns',rows:data.rows,columns:[
            {label:'Campaign',rowHeader:true,render:row=>el('div',{className:'cf-campaign-name-cell'},el('a',{className:'cf-campaign-name',text:row.name,attrs:{href:campaignLink(context,'campaign-detail',row.id)}}),row.goal&&el('span',{className:'cf-muted',text:row.goal.length>100?row.goal.slice(0,100)+'…':row.goal}))},
            {label:'Client',render:row=>!row.client_id?'—':canViewClients?el('a',{className:'cf-page-link',text:picker?.nameFor(row.client_id)||'View client',attrs:{href:context.link('client-detail',{params:{clientId:row.client_id}}),'aria-label':picker?.nameFor(row.client_id)||'View client for '+row.name}}):'Assigned'},
            {label:'Status',render:row=>createBadge({label:campaignStatusLabel(row.status),tone:campaignStatusTone(row.status)})},
            {label:'Starts',render:row=>row.starts_on||'—'},{label:'Ends',render:row=>row.ends_on||'—'},
            {label:'Budget',render:row=>campaignBudgetLabel(row.budget_total)},
            {label:'Actions',render:row=>el('a',{className:'cf-page-link',text:'View',attrs:{href:campaignLink(context,'campaign-detail',row.id),'aria-label':'View '+row.name}})}
        ]});results.replaceChildren(table,pager);
    }
    async function load(){
        if(!access.active())return;lastPage=null;summary.textContent='';results.replaceChildren(createSpinner({label:'Loading campaigns…'}));
        try{await scope.runLatest('campaigns',signal=>campaignApi.list(workspaceId,filters,{signal}),render);}
        catch(error){if(access.active())results.replaceChildren(createAlert({tone:'danger',message:campaignError(error,{list:true}).message}),el('div',{className:'cf-page-actions'},createButton({label:'Try again',variant:'outline',onClick:()=>void load()}),filters.page>1&&createButton({label:'First page',variant:'outline',onClick:()=>void go({...filters,page:1})})));}
    }
    root.replaceChildren(el('div',{className:'cf-page cf-campaign-page'},pageHeading({title:'Campaigns',description:'Plan and manage campaigns for your agency.',actions:canManage&&campaignAction('New campaign',campaignLink(context,'campaign-new'),'primary')}),el('section',{className:'cf-page-card'},form,summary,results)));
    void load();
}
