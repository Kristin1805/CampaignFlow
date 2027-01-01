import {el} from '../../utils/ui-dom.js';
import {createAlert,createButton,createInput,createSelect,createTable,createEmptyState} from '../../components/ui.js';
import {createPageScope} from '../../core/page-lifecycle.js';
import {documentApi} from '../../services/documents.js';
import {documentActions,documentTransitions,documentLabel,documentError,metadataPatch,sectionMutation} from '../../utils/document-data.js';
import {campaignTimestampLabel} from '../../utils/campaign-data.js';
import {bindDocumentContext} from './document-context.js';
import {metadataFields} from './document-form.js';
import {docLink,docPage,heading,card,action,link,badge,options,loading,failure,pager,period,dataGrid,sectionPreview,confirm} from './document-ui.js';

export function mount(context){
    const access=bindDocumentContext(context),{scope,workspaceId,timezone}=access,id=context.params.documentId;
    const top=el('div'),feedback=el('div',{attrs:{'aria-live':'polite'}}),body=el('div',{className:'cf-doc-stack'}),back=docLink(context,'documents');
    let busy=false,blocked=false,record=null,renderScope=null,editing=null;
    scope.onCleanup(()=>renderScope?.dispose());
    context.root.replaceChildren(docPage(top,feedback,body));
    const notify=(message,tone='success')=>feedback.replaceChildren(createAlert({tone,message}));
    const resetHeading=()=>top.replaceChildren(heading('Document details',null,action('Back to documents',back)));
    function lock(value){body.querySelectorAll('fieldset').forEach(node=>node.disabled=value);}
    async function mutate(job,{question=null,success='Document updated.',duplicate=false}={}){
        if(busy||blocked||!record||!access.active())return;
        busy=true;lock(true);
        try{
            if(question&&!await confirm(access,question)||!access.active())return;
            notify('Saving…','info');
            const result=await job();
            if(!access.active())return;
            if(duplicate){await context.navigate(docLink(context,'document-editor',result.id));return;}
            record=result;editing=null;render();notify(success);
        }catch(error){
            if(!access.active())return;
            const info=documentError(error,{mutation:true});blocked=info.refresh;
            notify(info.message,'danger');
            if(blocked)feedback.append(createButton({label:'Reload document',variant:'outline',onClick:()=>void load()}));
        }finally{busy=false;if(access.active())lock(blocked);}
    }
    function edit(mode){if(busy||blocked||!access.active())return;editing=mode;render();}
    function submitForm(form,run){
        renderScope.listen(form,'submit',e=>{e.preventDefault();if(busy||blocked)return;try{run();}catch(error){notify(error.message,'danger');}});
        return form;
    }
    function editorActions(label){return el('div',{className:'cf-page-actions'},createButton({label,type:'submit'}),createButton({label:'Cancel',variant:'ghost',onClick:()=>edit(null)}));}
    function metadata(doc,allowed,localAccess){
        const info=dataGrid([['Campaign',link(doc.campaign_name,context.link('campaign-detail',{params:{campaignId:doc.campaign_id}}))],['Category',documentLabel(doc.category)],['Owner',doc.owner.user.email],['Period',period(doc)],['Template',doc.template_version?doc.template_version.name+' · v'+doc.template_version.version:'Blank document'],['Revision',String(doc.revision)],['Version',String(doc.latest_version)],['Last updated',campaignTimestampLabel(doc.updated_at,timezone)]]);
        if(editing==='metadata'){
            const fields=metadataFields(localAccess,{doc,owner:allowed.owner});
            const form=submitForm(el('form',{className:'cf-doc-form',attrs:{novalidate:true}},fields.element,editorActions('Save details')),()=>{
                const values=fields.get();if(!metadataPatch(doc,values)){edit(null);return;}
                void mutate(()=>documentApi.update(workspaceId,doc,values,{signal:scope.signal}));
            });
            return card(el('h2',{text:'Edit document details'}),form);
        }
        return card(el('div',{className:'cf-doc-pager'},el('h2',{text:'Document information'}),allowed.edit&&!editing&&createButton({label:'Edit details',variant:'outline',onClick:()=>edit('metadata')})),doc.description&&el('p',{className:'cf-doc-content',text:doc.description}),info);
    }
    function content(doc,allowed){
        const sections=doc.structure_snapshot.sections;
        const nodes=sections.map(section=>{
            const value=doc.content.sections[section.id],mode='section:'+section.id;
            if(editing===mode){
                const field=createInput({label:section.title,type:'textarea',value:value??'',maxLength:10000,rows:8});
                return el('section',{className:'cf-doc-section'},submitForm(el('form',{className:'cf-doc-form'},field.element,editorActions('Save section')),()=>{
                    const values={id:section.id,value:field.control.value};if(!sectionMutation(doc,'text',values)){edit(null);return;}
                    void mutate(()=>documentApi.section(workspaceId,doc,'text',values,{signal:scope.signal}),{success:'Section saved.'});
                }));
            }
            return el('section',{className:'cf-doc-section'},el('div',{className:'cf-doc-pager'},el('h3',{text:section.title}),allowed.content&&!editing&&section.type==='plain_text'&&createButton({label:'Edit text',variant:'ghost',onClick:()=>edit(mode)})),sectionPreview(section,value));
        });
        if(editing==='add-section'){
            const title=createInput({label:'Section title',required:true,maxLength:255});
            nodes.push(el('section',{className:'cf-doc-section'},submitForm(el('form',{className:'cf-doc-form'},title.element,editorActions('Add section')),()=>{
                const values={id:'section-'+crypto.randomUUID(),title:title.control.value};
                sectionMutation(doc,'add',values);
                void mutate(()=>documentApi.section(workspaceId,doc,'add',values,{signal:scope.signal}),{success:'Section added.'});
            })));
        }
        return card(el('div',{className:'cf-doc-pager'},el('h2',{text:'Content'}),allowed.structure&&!editing&&sections.length<100&&createButton({label:'Add text section',variant:'outline',onClick:()=>edit('add-section')})),nodes.length?el('div',{className:'cf-doc-sections'},nodes):createEmptyState({title:'No sections yet',message:allowed.structure?'Add a text section to start writing.':'This document has no content sections.'}));
    }
    function lifecycle(doc,allowed){
        if(editing)return null;
        const status=allowed.status&&documentTransitions(doc.status).length?createSelect({label:'Next status',options:options(documentTransitions(doc.status)),value:documentTransitions(doc.status)[0]}):null;
        const buttons=[];
        if(status)buttons.push(el('div',{className:'cf-doc-status'},status.element,createButton({label:'Change status',onClick:()=>{
            const next=status.control.value;
            void mutate(()=>documentApi.status(workspaceId,doc,next,{signal:scope.signal}),{question:{title:'Change document status?',message:'Change to '+documentLabel(next)+'?',confirmLabel:'Change status'}});
        }})));
        for(const [kind,label,message] of [['duplicate','Duplicate','Create a separate draft copy with its own version history.'],['archive','Archive','Hide this document from active lists while retaining its history.'],['restore','Restore','Return this document to active lists.']]){
            if(allowed[kind])buttons.push(createButton({label:label+' document',variant:'outline',onClick:()=>void mutate(()=>documentApi.lifecycle(workspaceId,doc,kind,{signal:scope.signal}),{question:{title:label+' document?',message,confirmLabel:label,danger:kind==='archive'},duplicate:kind==='duplicate',success:kind==='archive'?'Document archived.':'Document restored.'})}));
        }
        return buttons.length?card(el('h2',{text:'Document actions'}),el('div',{className:'cf-doc-actions'},buttons)):null;
    }
    function history(doc){
        const host=el('div',{className:'cf-doc-stack'}),local=renderScope;
        async function loadVersions(page=1){
            if(!access.active()||!local.active())return;loading(host,'Loading versions…');
            try{await local.runLatest('versions',signal=>documentApi.versions(workspaceId,doc.id,page,{signal}),data=>{
                if(!access.active()||!local.active())return;
                host.replaceChildren(data.rows.length?createTable({caption:'Document version history',rows:data.rows,columns:[
                    {label:'Version',rowHeader:true,render:r=>'v'+r.version_number},
                    {label:'Operation',render:r=>documentLabel(r.operation_type)},
                    {label:'Revision',render:r=>String(r.document_revision)},
                    {label:'Changes',render:r=>String(r.change_count)},
                    {label:'Summary',render:r=>r.summary||'—'},
                    {label:'Created',render:r=>campaignTimestampLabel(r.created_at,timezone)}
                ]}):createEmptyState({title:'No versions',message:'There are no recorded versions yet.'}),pager(data,loadVersions,'Version pages'));
            });}catch(error){if(access.active()&&local.active())failure(host,error,()=>loadVersions(page));}
        }
        host.append(createButton({label:'Load version history',variant:'outline',onClick:()=>void loadVersions()}));
        return card(el('h2',{text:'Version history'}),host);
    }
    function render(){
        if(!access.active()||!record)return;
        renderScope?.dispose();renderScope=createPageScope();
        const doc=record,local=renderScope,localAccess={...access,scope:local,active:()=>access.active()&&local.active()},allowed=documentActions(access,doc);
        top.replaceChildren(heading(doc.title,doc.campaign_name,[badge(doc.status),doc.is_archived&&createAlert({tone:'warning',message:'Archived'}),action('Open editor',docLink(context,'document-editor',doc.id),'primary'),action('Back to documents',back)]));
        body.replaceChildren(el('fieldset',{className:'cf-doc-fieldset'},metadata(doc,allowed,localAccess),content(doc,allowed),lifecycle(doc,allowed),allowed.versions&&!editing&&history(doc)));
    }
    async function load(){
        if(!access.active()||busy)return;
        record=null;editing=null;blocked=false;renderScope?.dispose();feedback.replaceChildren();resetHeading();loading(body,'Loading document…');
        try{await scope.runLatest('document-detail',signal=>documentApi.detail(workspaceId,id,{signal}),doc=>{
            if(!access.active())return;if(doc.is_archived&&!access.canManage)throw Object.assign(new Error('Archived document'),{status:404});
            record=doc;render();
        });}catch(error){if(access.active())failure(body,error,load);}
    }
    void load();
}
