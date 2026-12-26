import {createPageScope} from '../../core/page-lifecycle.js';
import {el} from '../../utils/ui-dom.js';
import {createAlert,createButton,createSelect,setButtonDisabled} from '../../components/ui.js';
import {createReferencePicker} from '../../components/inputs/reference-picker.js';
import {campaignApi} from '../../services/campaigns.js';
import {documentApi} from '../../services/documents.js';
import {isWorkspaceId} from '../../services/organizations.js';
import {createDocumentPayload,documentError,documentLabel} from '../../utils/document-data.js';
import {bindDocumentContext} from './document-context.js';
import {metadataFields} from './document-form.js';
import {docLink,docPage,heading,card,action,previewSections} from './document-ui.js';
export function mount(context){
    const access=bindDocumentContext(context),{scope,workspaceId}=access;
    const requested=context.query.get('campaign_id'),campaign=createReferencePicker({access,key:'new-doc-campaign',label:'Campaign',emptyLabel:'Select campaign',initialId:isWorkspaceId(requested)?requested:null,loadPage:(page,signal)=>campaignApi.list(workspaceId,{page},{signal}),labelFor:r=>r.name});
    const mode=createSelect({label:'Create from',name:'mode',value:'blank',options:[{value:'blank',label:'Blank document'},{value:'generate',label:'Published template'}]});
    const fields=metadataFields(access,{owner:access.canManage});
    const templateHost=el('div',{className:'cf-doc-stack'}),feedback=el('div',{attrs:{'aria-live':'polite'}}),previewHost=el('div',{className:'cf-doc-stack'}),auto=createSelect({label:'Populate placeholders',options:[{value:'yes',label:'Yes — use campaign data'},{value:'no',label:'No — keep defaults'}],value:'yes'});
    let template=null,templateScope=null,preview=null,busy=false,blocked=false;
    const back=docLink(context,'documents'),submit=createButton({label:'Create document',type:'submit'}),previewButton=createButton({label:'Preview template',variant:'outline',onClick:()=>void run(true)});
    const form=el('form',{className:'cf-doc-form',attrs:{novalidate:true}},mode.element,campaign.element,templateHost,fields.element,feedback,el('div',{className:'cf-page-actions'},previewButton,submit,action('Cancel',back)));
    // Lazy template choices: use a disposable child scope if switching modes.
    function switchMode(){
        preview=null;previewHost.replaceChildren();feedback.replaceChildren();
        const generate=mode.control.value==='generate';
        fields.categoryHost.hidden=generate;previewButton.hidden=!generate;
        if(generate&&!template){
            templateScope=scopeForTemplate();const local=templateScope;
            template=createReferencePicker({access:{...access,scope:local,active:()=>access.active()&&local.active()},key:'new-doc-template',label:'Published template',emptyLabel:'Select a template',loadPage:(page,signal)=>documentApi.templates(workspaceId,page,{signal}),labelFor:r=>r.name+' · v'+r.latest_version});
            templateHost.replaceChildren(template.element,auto.element);
        }else if(!generate){templateScope?.dispose();templateScope=null;template=null;templateHost.replaceChildren();}
        templateHost.hidden=!generate;
    }
    // Local scope prevents late template loads from contaminating a new picker.
    function scopeForTemplate(){const child=createPageScope();scope.onCleanup(()=>child.dispose());return child;}
    function disable(value){
        mode.setDisabled(value);campaign.setDisabled(value);fields.disable(value);template?.setDisabled(value);auto.setDisabled(value);setButtonDisabled(submit,value);setButtonDisabled(previewButton,value);
    }
    function payload(){
        const generate=mode.control.value==='generate',campaignId=campaign.getValue();
        if(!campaignId||!campaign.isVerified())throw new TypeError('Choose a verified campaign from the list.');
        if(generate&&(!template?.getValue()||!template.isVerified()))throw new TypeError('Choose a published template.');
        return createDocumentPayload(mode.control.value,{...fields.get({includeCategory:!generate}),campaign_id:campaignId,...(generate?{template_id:template.getValue(),populate_placeholders:auto.control.value==='yes'}:{})});
    }
    async function run(onlyPreview){
        if(busy||blocked||!access.active())return;
        let values;
        try{values=payload();}catch(e){feedback.replaceChildren(createAlert({tone:'danger',message:e.message==='Invalid document metadata'?'Enter a valid title and document details.':e.message}));return;}
        const generate=mode.control.value==='generate',fingerprint=JSON.stringify(values);
        if(generate&&!onlyPreview&&preview?.fingerprint!==fingerprint){preview=null;previewHost.replaceChildren();feedback.replaceChildren(createAlert({tone:'warning',message:'Preview the current template and form values before creating the document.'}));return;}
        busy=true;disable(true);feedback.replaceChildren(createAlert({tone:'info',message:onlyPreview?'Generating preview…':'Creating document…'}));
        try{
            if(onlyPreview){
                const result=await documentApi.preview(workspaceId,values,{signal:scope.signal});
                if(!access.active())return;
                preview={fingerprint,version:result.template_version_id};
                previewHost.replaceChildren(card(el('h2',{text:'Preview · '+result.title}),el('p',{className:'cf-muted',text:documentLabel(result.category)+' · Template version '+result.template_version}),el('p',{text:result.warnings+' warnings · '+result.unresolved+' unresolved placeholders · '+result.missing+' required fields empty'}),previewSections(result)));
                feedback.replaceChildren(createAlert({tone:'success',message:'Preview ready. Create the document to save it.'}));
            }else{
                const doc=await documentApi.create(workspaceId,mode.control.value,{...values,...(generate?{template_version_id:preview.version}:{})},{signal:scope.signal});
                if(access.active())await context.navigate(docLink(context,'document-editor',doc.id),{replace:true});
            }
        }catch(error){
            if(!access.active())return;const info=documentError(error,{mutation:!onlyPreview});blocked=!onlyPreview&&info.refresh;preview=null;previewHost.replaceChildren();
            feedback.replaceChildren(createAlert({tone:'danger',message:info.message}),blocked&&action('Check documents',back));
        }finally{busy=false;if(access.active())disable(blocked);}
    }
    scope.listen(mode.control,'change',switchMode);
    scope.listen(form,'input',()=>{if(preview){preview=null;previewHost.replaceChildren();}});
    scope.listen(form,'change',()=>{if(preview){preview=null;previewHost.replaceChildren();}});
    scope.listen(form,'submit',e=>{e.preventDefault();void run(false);});
    switchMode();
    if(isWorkspaceId(requested))void scope.runLatest('document-campaign-prefill',signal=>campaignApi.detail(workspaceId,requested,{signal}),row=>campaign.verifySelection(row)).catch(()=>{});
    context.root.replaceChildren(docPage(heading('New document','Choose a campaign and start from scratch or a published template.',action('Back to documents',back)),card(form),previewHost));
}
