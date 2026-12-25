import { createConfirmDialog, createAlert, setButtonLoading } from '../../components/ui.js';
import { organizationError } from '../../utils/organization-data.js';

export function createMutationRunner({ scope, feedback }) {
    let busy=false;
    const available=()=>scope.active()&&!busy;
    async function run({ button, action, success, after, failure, fields=[] }) {
        if(!available())return {status:'busy'};
        busy=true;
        feedback.replaceChildren();
        if(button)setButtonLoading(button,true);
        try {
            const result=await action();
            if(!scope.active())return {status:'stale'};
            feedback.replaceChildren(createAlert({tone:'success',message:success}));
            await after?.(result);
            return {status:'success'};
        } catch(error) {
            if(!scope.active())return {status:'stale'};
            const info=organizationError(error,{mutation:true,fields});
            feedback.replaceChildren(createAlert({tone:'danger',message:info.message}));
            await failure?.(info,error);
            return {status:'error',info};
        } finally {
            busy=false;
            scope.commit(()=>{if(button)setButtonLoading(button,false);});
        }
    }
    async function confirm({title,message,confirmLabel='Confirm',danger=false}) {
        if(!available())return false;
        // Reserve the mutation lock during the native modal as well.
        busy=true;
        const dialog=createConfirmDialog({title,message,confirmLabel,danger});
        document.body.append(dialog.element);
        const untrack=scope.onCleanup(()=>dialog.destroy());
        try { return await dialog.open() && scope.active(); }
        finally {untrack();dialog.destroy();busy=false;}
    }
    return {run,confirm,available};
}
