import { el } from '../../utils/ui-dom.js';
import { createAlert, createButton, createInput, setButtonLoading } from '../../components/ui.js';
import { createAgencyAccessLayout } from '../../components/layouts/agency-access-layout.js';
import { organizationApi } from '../../services/organizations.js';
import { checkedMember, organizationError } from '../../utils/organization-data.js';
import { parseInvitationToken, peekInvitationToken, clearInvitationToken } from '../../workspace/invitation-token.js';

export function mount(context) {
    const {root,scope,store,workspace,navigate,link}=context;
    const user=store.getState().auth.user;
    const tokenField=createInput({label:'Invitation code',name:'invitation',type:'password',maxLength:43,autocomplete:'off',hint:'Enter the code from your invitation link.'});
    const pending=peekInvitationToken();
    // Never place the captured token into the DOM, history state or browser storage.
    if(pending)tokenField.element.hidden=true;
    const feedback=el('div',{attrs:{'aria-live':'polite'}});
    const submit=createButton({label:'Accept invitation',type:'submit'});
    const cancel=createButton({label:'Cancel',variant:'outline',onClick:()=>{clearInvitationToken();void navigate('/',{replace:true});}});
    const form=el('form',{className:'cf-org-form',attrs:{novalidate:true}},feedback,
        pending&&el('p',{text:'Invitation link received. Confirm to request membership.'}),tokenField.element,
        el('div',{className:'cf-org-actions'},submit,cancel));
    let busy=false;
    scope.onCleanup(()=>{tokenField.control.value='';});
    scope.listen(form,'submit',async event=>{
        event.preventDefault();if(busy||!scope.active())return;
        const token=parseInvitationToken(peekInvitationToken()||tokenField.control.value);
        if(!token){tokenField.setError('Enter the valid invitation code from the email.');return;}
        busy=true;feedback.replaceChildren();setButtonLoading(submit,true);tokenField.setDisabled(true);cancel.disabled=true;
        workspace.invalidateDirectory();
        try{
            const raw=await organizationApi.accept(token,{signal:scope.signal});
            const membership=checkedMember(raw,raw?.workspace_id);
            if(membership.user_id!==user.id)throw new TypeError('Unexpected membership');
            if(!scope.active())return;
            clearInvitationToken();tokenField.control.value='';
            workspace.invalidateDirectory();
            await navigate(link('workspace-detail',{params:{workspaceId:membership.workspace_id}}),{replace:true});
        }catch(error){
            scope.commit(()=>feedback.replaceChildren(createAlert({tone:'danger',message:organizationError(error,{mutation:true}).message})));
        }finally{scope.commit(()=>{busy=false;setButtonLoading(submit,false);tokenField.setDisabled(false);cancel.disabled=false;});}
    });
    root.replaceChildren(createAgencyAccessLayout(context, {
        title: 'Accept invitation', description: 'Join an agency using the invited email account.', content: form
    }));
}
