import { el } from '../../utils/ui-dom.js';
import { createAlert,createBadge,createButton,createConfirmDialog,createSelect,createSpinner,setButtonLoading } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { campaignApi } from '../../services/campaigns.js';
import { clientApi } from '../../services/clients.js';
import { allowedCampaignTransitions,campaignStatusLabel,campaignStatusTone,campaignBudgetLabel,campaignTimestampLabel,campaignError,readCampaignFilters } from '../../utils/campaign-data.js';
import { bindCampaignContext } from './campaign-context.js';
import { campaignAction,campaignLink } from './campaign-links.js';

export function mount(context){
    const {root}=context,access=bindCampaignContext(context),{scope,workspaceId,timezone,canManage,canArchive,canViewClients}=access;
    const id=context.params.campaignId,back=campaignLink(context,'campaigns');
    const heading=el('div'),feedback=el('div',{attrs:{'aria-live':'polite'}}),body=el('div',{className:'cf-campaign-detail-body'});
    let busy=false,clientRecord=null;
    root.replaceChildren(el('div',{className:'cf-page cf-campaign-page'},heading,feedback,body));
    const setHeading=record=>heading.replaceChildren(pageHeading({title:record?.name||'Campaign details',actions:[campaignAction('Back to campaigns',back),record&&campaignAction('View tasks',context.link('campaign-tasks',{params:{campaignId:record.id}})),record&&access.role!=='guest'&&campaignAction('View documents',context.link('documents',{query:{campaign_id:record.id}})),record&&canManage&&campaignAction('Edit campaign',campaignLink(context,'campaign-edit',id),'primary')]}));
    function clientValue(record){
        if(!record.client_id)return 'No client';if(!canViewClients)return 'Assigned client';
        const link=el('a',{className:'cf-page-link',text:clientRecord?.id===record.client_id?clientRecord.name:'View client',attrs:{href:context.link('client-detail',{params:{clientId:record.client_id}})}});
        if(clientRecord?.id!==record.client_id){
            void (async()=>{try{await scope.runLatest('campaign-detail-client',signal=>clientApi.detail(workspaceId,record.client_id,{signal}),client=>{if(access.active()){clientRecord=client;link.textContent=client.name;}});}catch{/* Client lookup is optional; the campaign remains available. */}})();
        }return link;
    }
    function detailCard(record){
        const items=[['Client',clientValue(record)],['Start date',record.starts_on||'—'],['End date',record.ends_on||'—'],['Launch',campaignTimestampLabel(record.launch_at,timezone)],['Total budget',campaignBudgetLabel(record.budget_total)],['Revision',String(record.revision)],['Created',campaignTimestampLabel(record.created_at,timezone)],['Updated',campaignTimestampLabel(record.updated_at,timezone)]];
        return el('section',{className:'cf-page-card'},el('div',{className:'cf-campaign-overview-title'},el('h2',{text:'Campaign information'}),createBadge({label:campaignStatusLabel(record.status),tone:campaignStatusTone(record.status)})),
            el('div',{className:'cf-campaign-text'},el('h3',{text:'Goal'}),el('p',{text:record.goal||'No goal provided.'})),el('div',{className:'cf-campaign-text'},el('h3',{text:'Description'}),el('p',{text:record.description||'No description provided.'})),
            el('dl',{className:'cf-campaign-metadata'},items.map(([label,value])=>el('div',{},el('dt',{text:label}),el('dd',{},value)))));
    }
    async function confirmAction({title,message,confirmLabel,danger=false}){
        const dialog=createConfirmDialog({title,message,confirmLabel,danger});document.body.append(dialog.element);
        const untrack=scope.onCleanup(()=>dialog.destroy());
        try{return await dialog.open()&&access.active();}finally{untrack();dialog.destroy();}
    }
    function hideActionsAfterUnconfirmedOutcome(info){
        setHeading(null);body.replaceChildren(el('section',{className:'cf-page-card'},createButton({label:'Check current campaign',variant:'outline',onClick:()=>void load()})));
        feedback.replaceChildren(createAlert({tone:'danger',message:info.message}));
    }
    async function mutate(record,button,{nextStatus=null,archive=false}={}){
        if(busy||!access.active()||(!archive&&(!canManage||!allowedCampaignTransitions(record.status).includes(nextStatus)))||(archive&&!canArchive))return;
        busy=true;
        try{
            const confirmed=await confirmAction(archive?{title:'Archive campaign?',message:'Archiving hides this campaign and closes its active approval requests. Historical records are retained. The API does not provide a restore operation.',confirmLabel:'Archive campaign',danger:true}:{title:'Change campaign status?',message:`Change status from ${campaignStatusLabel(record.status)} to ${campaignStatusLabel(nextStatus)}.${['completed','cancelled'].includes(nextStatus)?' This is a terminal status.':''}`,confirmLabel:'Change status',danger:nextStatus==='cancelled'});
            if(!confirmed||!access.active())return;
            feedback.replaceChildren();setButtonLoading(button,true);
            if(archive){
                await campaignApi.archive(workspaceId,id,{signal:scope.signal});
                if(access.active())await context.navigate(campaignLink(context,'campaigns',null,{...readCampaignFilters(context.query),page:1}),{replace:true});
            }else{
                const changed=await campaignApi.changeStatus(workspaceId,id,nextStatus,{signal:scope.signal});
                if(access.active()){render(changed);feedback.replaceChildren(createAlert({tone:'success',message:'Campaign status updated.'}));}
            }
        }catch(error){
            if(!access.active())return;const info=campaignError(error,{mutation:true});
            if(info.uncertain||error?.status===403||error?.status===404||(error?.status===400&&info.fields.status))hideActionsAfterUnconfirmedOutcome(info);
            else feedback.replaceChildren(createAlert({tone:'danger',message:info.message}));
        }finally{busy=false;if(access.active())setButtonLoading(button,false);}
    }
    function render(record){
        if(!access.active())return;setHeading(record);
        const sections=[detailCard(record)],transitions=allowedCampaignTransitions(record.status);
        if(canManage){
            const choices=transitions.length?createSelect({label:'Next status',name:'status',options:transitions.map(value=>({value,label:campaignStatusLabel(value)})),value:transitions[0]}):null;
            const button=choices&&createButton({label:'Update status',onClick:()=>void mutate(record,button,{nextStatus:choices.control.value})});
            sections.push(el('section',{className:'cf-page-card'},el('h2',{text:'Campaign status'}),choices?el('div',{className:'cf-campaign-status-controls'},choices.element,button):el('p',{className:'cf-muted',text:'This is a terminal status. No further status transitions are available.'})));
        }
        if(canArchive){const button=createButton({label:'Archive campaign',variant:'outline',onClick:()=>void mutate(record,button,{archive:true})});sections.push(el('section',{className:'cf-page-card'},el('h2',{text:'Archive campaign'}),el('p',{className:'cf-muted',text:'Remove this campaign from active lists while retaining its records.'}),el('div',{className:'cf-page-actions'},button)));}
        body.replaceChildren(...sections);
    }
    async function load(){
        if(!access.active())return;setHeading(null);feedback.replaceChildren();body.replaceChildren(createSpinner({label:'Loading campaign…'}));
        try{await scope.runLatest('campaign-details',signal=>campaignApi.detail(workspaceId,id,{signal}),render);}
        catch(error){if(access.active())body.replaceChildren(el('section',{className:'cf-page-card'},createAlert({tone:'danger',message:campaignError(error).message}),createButton({label:'Try again',variant:'outline',onClick:()=>void load()})));}
    }void load();
}
