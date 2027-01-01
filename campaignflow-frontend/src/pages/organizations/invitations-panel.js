import { el } from '../../utils/ui-dom.js';
import { createButton, createInput, createSelect, createTable, createBadge } from '../../components/ui.js';
import { organizationApi, invitePayload } from '../../services/organizations.js';
import { checkedInvitation, ROLE_OPTIONS, dateLabel } from '../../utils/organization-data.js';
import { createPagedSection } from './paged-section.js';
import { createMutationRunner } from './mutation.js';

export function createInvitationsPanel({ scope, workspaceId, onLostAccess }) {
    const feedback=el('div',{attrs:{'aria-live':'polite'}});
    const runner=createMutationRunner({scope,feedback});
    const email=createInput({label:'Invite by email',name:'email',type:'email',required:true,maxLength:254});
    const role=createSelect({label:'Invitation role',name:'role',options:ROLE_OPTIONS,value:'member'});
    const submit=createButton({label:'Send invitation',type:'submit'});
    const form=el('form',{className:'cf-org-invite-form'},email.element,role.element,submit);
    const list=createPagedSection({
        scope,workspaceId,key:'invitations',parse:checkedInvitation,
        fetchPage:(page,signal)=>organizationApi.invitations(workspaceId,page,{signal}),
        renderRows:rows=>createTable({caption:'Agency invitations',rows,emptyMessage:'No invitations found.',columns:[
            {key:'email',label:'Email',rowHeader:true},
            {key:'role',label:'Role'},
            {key:'status',label:'Status',render:row=>{
                const expired=row.status==='pending'&&Number.isFinite(Date.parse(row.expires_at))&&Date.parse(row.expires_at)<=Date.now();
                return createBadge({label:expired?'Expired':row.status,tone:row.status==='accepted'?'success':row.status==='pending'&&!expired?'warning':'neutral'});
            }},
            {key:'expires_at',label:'Expires',render:row=>dateLabel(row.expires_at)},
            {key:'actions',label:'Actions',render:row=>{
                if(row.status!=='pending')return '—';
                const button=createButton({label:'Revoke',variant:'outline'});
                button.addEventListener('click',async()=>{
                    if(!await runner.confirm({title:'Revoke invitation?',message:'The invitation can no longer be accepted.',confirmLabel:'Revoke invitation',danger:true}))return;
                    await runner.run({button,action:()=>organizationApi.revoke(workspaceId,row.id,{signal:scope.signal}),success:'Invitation revoked.',after:()=>list.load(1),
                        failure:async(info,error)=>{if(error?.status===403||error?.status===404)await onLostAccess(error);}});
                });
                return button;
            }}
        ]})
    });
    scope.listen(form,'submit',async event=>{
        event.preventDefault();if(!runner.available())return;
        email.setError(null);
        let payload;
        try{payload=invitePayload({email:email.control.value,role:role.control.value});}
        catch{email.setError('Enter a valid email address.');return;}
        email.setDisabled(true);role.setDisabled(true);
        try{
            await runner.run({button:submit,action:async()=>checkedInvitation(await organizationApi.invite(workspaceId,payload,{signal:scope.signal}),workspaceId),
                success:'Invitation created. Email delivery is handled by the backend.',after:()=>{email.control.value='';return list.load(1);},
                fields:['email','role'],failure:async(info,error)=>{
                    email.setError(info.fields.email||null);role.setError(info.fields.role||null);
                    if(error?.status===403||error?.status===404)await onLostAccess(error);
                }});
        }finally{scope.commit(()=>{email.setDisabled(false);role.setDisabled(false);});}
    });
    void list.load();
    return el('section',{className:'cf-page-card cf-org-section'},el('h2',{text:'Invitations'}),el('p',{className:'cf-muted',text:'Invite someone to this agency. They must accept using the matching account.'}),feedback,form,list.element);
}
