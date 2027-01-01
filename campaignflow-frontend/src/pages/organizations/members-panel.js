import { el } from '../../utils/ui-dom.js';
import { createButton, createSelect, createTable, createBadge, setButtonDisabled } from '../../components/ui.js';
import { organizationApi } from '../../services/organizations.js';
import { checkedMember, ROLE_OPTIONS, dateLabel } from '../../utils/organization-data.js';
import { createPagedSection } from './paged-section.js';
import { createMutationRunner } from './mutation.js';

export function createMembersPanel({ scope, workspaceId, canManage, userId, onSelfChange, onLostAccess }) {
    const feedback=el('div',{attrs:{'aria-live':'polite'}});
    const runner=createMutationRunner({scope,feedback});
    const list=createPagedSection({
        scope,workspaceId,key:'members',parse:checkedMember,
        fetchPage:(page,signal)=>organizationApi.members(workspaceId,page,{signal}),
        renderRows:rows=>createTable({caption:'Agency members',rows,emptyMessage:'No members found.',columns:[
            {key:'user_id',label:'Member',rowHeader:true,render:member=>el('div',{className:'cf-org-member'},member.user_id===userId&&el('strong',{text:'You'}),el('code',{text:member.user_id}))},
            {key:'role',label:'Role',render:member=>createBadge({label:member.role,tone:member.role==='admin'?'info':'neutral'})},
            {key:'created_at',label:'Added',render:member=>dateLabel(member.created_at)},
            ...(canManage?[{key:'actions',label:'Actions',render:member=>memberActions(member)}]:[])
        ]})
    });
    function memberActions(member) {
        const role=createSelect({label:'Role for '+(member.user_id===userId?'your account':member.user_id),options:ROLE_OPTIONS,value:member.role});
        role.element.classList.add('cf-org-role-field');
        const save=createButton({label:'Save role',variant:'outline',disabled:true});
        const remove=createButton({label:'Remove',variant:'danger'});
        // These controls are recreated with each list render, so their listeners are local to the row.
        role.control.addEventListener('change',()=>{setButtonDisabled(save,role.control.value===member.role);});
        async function finish(self) {
            if(self)await onSelfChange();
            else await list.load(1);
        }
        async function failed(info,error,self) {
            if(error?.status===403 || error?.status===404) { await onLostAccess(error); return; }
            if(info.uncertain && self)await onSelfChange();
        }
        save.addEventListener('click',async()=>{
            const newRole=role.control.value;
            if(newRole===member.role||!runner.available())return;
            if(!await runner.confirm({title:'Change member role?',message:'Change this member’s access from '+member.role+' to '+newRole+'?',confirmLabel:'Change role'}))return;
            if(!scope.active())return;
            role.setError(null);role.setDisabled(true);
            try{await runner.run({button:save,action:async()=>{
                    const updated=checkedMember(await organizationApi.updateRole(workspaceId,member.id,newRole,{signal:scope.signal}),workspaceId);
                    if(updated.id!==member.id || updated.user_id!==member.user_id || updated.role!==newRole)throw new TypeError('Unexpected updated member');
                    return updated;
                },fields:['role'],
                success:'Member role updated.',after:()=>finish(member.user_id===userId),failure:(info,error)=>{role.setError(info.fields.role||null);return failed(info,error,member.user_id===userId);}});
            }finally{scope.commit(()=>role.setDisabled(false));}
        });
        remove.addEventListener('click',async()=>{
            if(!runner.available())return;
            if(!await runner.confirm({title:'Remove member?',message:member.user_id===userId?'You may lose access to this agency. The server will prevent removing the last admin.':'Remove this membership? Existing protected records may prevent removal.',confirmLabel:'Remove member',danger:true}))return;
            if(!scope.active())return;
            await runner.run({button:remove,action:()=>organizationApi.removeMember(workspaceId,member.id,{signal:scope.signal}),
                success:'Membership removed.',after:()=>finish(member.user_id===userId),failure:(info,error)=>failed(info,error,member.user_id===userId)});
        });
        return el('div',{className:'cf-org-row-actions'},role.element,save,remove);
    }
    const element=el('section',{className:'cf-page-card cf-org-section'},el('h2',{text:'Members'}),
        el('p',{className:'cf-muted',text:'The current API identifies members by user ID.'}),feedback,list.element);
    void list.load();
    return element;
}
