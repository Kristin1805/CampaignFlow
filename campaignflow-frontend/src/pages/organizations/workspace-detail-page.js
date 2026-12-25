import { el } from '../../utils/ui-dom.js';
import { createPageScope } from '../../core/page-lifecycle.js';
import { createAlert, createButton, createSpinner } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { createOrganizationForm } from './organization-form.js';
import { createMembersPanel } from './members-panel.js';
import { createInvitationsPanel } from './invitations-panel.js';
import { organizationApi, isWorkspaceId } from '../../services/organizations.js';
import { checkedWorkspace, workspacePermissions, DAY_LABELS, organizationError } from '../../utils/organization-data.js';

export function mount(context) {
    const {root,scope,store,workspace,params}=context;
    const id=params.workspaceId;
    if(!isWorkspaceId(id))throw Object.assign(new Error('Invalid agency'),{status:404});
    const userId=store.getState().auth.user.id;
    let sectionScope=null;
    scope.onCleanup(()=>sectionScope?.dispose());
    function clearSections(){sectionScope?.dispose();sectionScope=null;}
    function currentActive(){return workspace.getCurrent().id===id;}
    function heading(title, description, actions) {
        return pageHeading({title,description,actions:[el('a',{className:'cf-button cf-button--outline',text:'Dashboard',attrs:{href:'/'}}),actions]});
    }
    async function load(message=null) {
        if(!scope.active())return;
        clearSections();
        root.replaceChildren(el('div',{className:'cf-page'},heading('Agency details'),message&&createAlert(message),createSpinner({label:'Verifying agency…'})));
        try{
            await scope.runLatest('workspace-detail',async signal=>checkedWorkspace(await organizationApi.detail(id,{signal}),id),data=>render(data,message));
        }catch(error){
            if(!scope.active())return;
            if([403,404].includes(error?.status)&&currentActive()){workspace.clear();return;}
            root.replaceChildren(el('div',{className:'cf-page'},heading('Agency unavailable'),createAlert({tone:'danger',message:organizationError(error).message}),
                createButton({label:'Try again',variant:'outline',onClick:()=>void load()})));
        }
    }
    async function refreshMembership() {
        workspace.invalidateDirectory();
        if(currentActive()) {await workspace.select(id,{recheck:true});return;}
        await load();
    }
    async function lostAccess(error) {
        // Re-read actual role/access; do not retain admin actions on a stale role.
        if(!scope.active())return;
        await load({tone:'warning',message:organizationError(error).message});
    }
    function render(data,message) {
        if(!scope.active())return;
        clearSections();
        const child=createPageScope();
        sectionScope=child;
        const permissions=workspacePermissions(data.role);
        const info=el('dl',{className:'cf-org-overview'},
            ...[['Your role',data.role],['Time zone',data.timezone],['Working days',data.working_days.map(index=>DAY_LABELS[index]).join(', ')],['Hours per day',String(data.working_hours_per_day)]].map(([label,value])=>el('div',{},el('dt',{text:label}),el('dd',{text:value}))));
        const sections=[el('section',{className:'cf-page-card'},el('h2',{text:'Overview'}),info)];
        if(permissions.manage){
            const form=createOrganizationForm({scope:child,initial:data,submitLabel:'Save changes',onSubmit:async values=>{
                workspace.invalidateDirectory();
                try{checkedWorkspace(await organizationApi.update(id,values,{signal:child.signal}),id);}
                catch(error){
                    if([403,404].includes(error?.status)&&child.active())await lostAccess(error);
                    throw error;
                }
                if(!child.active())return;
                if(currentActive())await workspace.select(id,{recheck:true});
                else await load({tone:'success',message:'Agency settings saved.'});
            }});
            sections.push(el('section',{className:'cf-page-card'},el('h2',{text:'Agency settings'}),form));
        }
        if(permissions.members)sections.push(createMembersPanel({scope:child,workspaceId:id,canManage:permissions.manage,userId,onSelfChange:refreshMembership,onLostAccess:lostAccess}));
        if(permissions.invitations)sections.push(createInvitationsPanel({scope:child,workspaceId:id,onLostAccess:lostAccess}));
        root.replaceChildren(el('div',{className:'cf-page'},heading(data.name,'Manage your agency, team and invitations.',el('a',{className:'cf-button cf-button--outline',text:'Join via invitation',attrs:{href:'/invitations/accept'}})),message&&createAlert(message),sections));
    }
    void load();
}
