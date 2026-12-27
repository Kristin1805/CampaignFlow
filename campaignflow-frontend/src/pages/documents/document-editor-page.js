import {el} from '../../utils/ui-dom.js';
import {createAlert,createButton,createTable} from '../../components/ui.js';
import {documentApi} from '../../services/documents.js';
import {documentEditorApi} from '../../services/document-editor.js';
import {documentActions,documentError} from '../../utils/document-data.js';
import {emptyRichText,renderRichText,readRichText} from '../../utils/rich-text.js';
import {bindDocumentContext} from './document-context.js';
import {createEditorSaveController} from './editor-save-controller.js';
import {docLink,docPage,heading,badge,loading,failure,pager,sectionPreview,displayValue} from './document-ui.js';

export function mount(context){
    const access=bindDocumentContext(context),{scope,workspaceId}=access,id=context.params.documentId;
    const top=el('div'),feedback=el('div',{attrs:{'aria-live':'polite'}}),host=el('div',{className:'cf-editor-host'});
    context.root.replaceChildren(docPage(top,feedback,host));
    let controller=null,invalid=new Set(),editableNodes=[],virtual=null,activeEditor=null,savedRange=null,toolbar=[],saveButton,appendButton,doc=null;
    const canEdit=d=>documentActions(access,d).content;
    const canStructure=d=>documentActions(access,d).structure;
    const notice=(message,tone='danger')=>feedback.replaceChildren(createAlert({message,tone}));
    const dirty=()=>Boolean(invalid.size||controller?.snapshot().dirty||controller?.snapshot().busy);
    const leave=()=>!access.active()||!dirty()||window.confirm('There are unsaved document changes. Leave and discard them?');
    context.setBeforeLeave?.(leave);
    scope.listen(window,'beforeunload',event=>{if(access.active()&&dirty()){event.preventDefault();event.returnValue='';}});
    scope.onCleanup(()=>{controller?.dispose();savedRange=null;activeEditor=null;});
    const status=el('span',{className:'cf-editor-save-status',attrs:{role:'status'},text:'Loading…'});
    function updateControls(state){
        if(!access.active())return;
        doc=state.record;
        const writable=canEdit(doc)&&!state.blocked;
        for(const node of editableNodes){
            const allowed=writable&&(!node.dataset.virtual||Object.hasOwn(doc.content.sections,node.dataset.section)||canStructure(doc));
            if(node.tagName==='TEXTAREA')node.readOnly=!allowed;
            else node.contentEditable=String(allowed);
        }
        if(virtual&&Object.hasOwn(doc.content.sections,virtual.dataset.section)){delete virtual.dataset.virtual;virtual=null;}
        for(const b of toolbar)b.disabled=!writable||!activeEditor||activeEditor.contentEditable!=='true';
        if(saveButton)saveButton.disabled=!writable||state.busy||!state.dirty||!!invalid.size;
        if(appendButton)appendButton.disabled=!writable||!canStructure(doc)||!!virtual||doc.structure_snapshot.sections.length>=100;
        status.textContent=state.blocked?'Save stopped':invalid.size?'Unsaved · invalid content':state.busy?'Saving…':state.dirty?'Unsaved changes':writable?'All changes saved':'Read-only';
        status.dataset.state=state.blocked||invalid.size?'error':state.busy||state.dirty?'pending':'saved';
        if(state.blocked){
            const info=documentError(state.error,{mutation:true});
            notice(info.message+' Your unsaved text is still on this page. Copy it before reloading.');
            feedback.append(createButton({label:'Reload document',variant:'outline',onClick:()=>{if(leave())void context.refresh();}}));
        }
    }
    function changed(node,read){
        if(!access.active()||controller.snapshot().blocked)return;
        try{
            const value=read();invalid.delete(node);
            controller.edit(node.dataset.section,value);
            if(!invalid.size)feedback.replaceChildren();
        }catch(error){invalid.add(node);notice(error.message||'This document content is not supported.');updateControls(controller.snapshot());}
    }
    const selected=()=>{const sel=document.getSelection();return sel?.rangeCount?sel.getRangeAt(0):null;};
    function remember(){
        const range=selected();
        if(range&&activeEditor?.contains(range.commonAncestorContainer)){savedRange=range.cloneRange();}
    }
    scope.listen(document,'selectionchange',remember);
    function command(name,value){
        if(!access.active()||!activeEditor||activeEditor.contentEditable!=='true'||!savedRange||!activeEditor.contains(savedRange.commonAncestorContainer))return;
        const range=savedRange.cloneRange();
        activeEditor.focus({preventScroll:true});
        const sel=document.getSelection();sel.removeAllRanges();sel.addRange(range);
        try{
            if(!document.execCommand(name,false,value??null)){notice('This formatting action is unavailable in your browser.','warning');return;}
            changed(activeEditor,()=>readRichText(activeEditor));remember();
        }catch{notice('This formatting action is unavailable.','warning');}
    }
    function tool(label,display,cmd,value){
        const button=el('button',{className:'cf-editor-tool',attrs:{type:'button',title:label,'aria-label':label},text:display});
        scope.listen(button,'pointerdown',e=>e.preventDefault());
        scope.listen(button,'click',()=>command(cmd,value));toolbar.push(button);return button;
    }
    function group(...controls){return el('div',{className:'cf-editor-tool-group',attrs:{role:'group'}},controls);}
    function autoHeight(node){node.style.height='auto';node.style.height=node.scrollHeight+2+'px';}
    function plain(section,value){
        const node=el('textarea',{className:'cf-editor-plain',attrs:{'aria-label':section.title,maxlength:10000,rows:1}});
        node.value=typeof value==='string'?value:'';node.dataset.section=section.id;editableNodes.push(node);
        scope.listen(node,'focus',()=>{activeEditor=null;savedRange=null;updateControls(controller.snapshot());});
        scope.listen(node,'input',()=>{autoHeight(node);changed(node,()=>node.value);});
        requestAnimationFrame(()=>{if(scope.active()&&node.isConnected)autoHeight(node);});return node;
    }
    function rich(section,value,isVirtual=false){
        const node=el('div',{className:'cf-editor-rich',attrs:{role:'textbox','aria-multiline':'true','aria-label':section.title,spellcheck:'true',tabindex:'0','data-placeholder':'Start writing your document…'}});
        try{node.replaceChildren(...renderRichText(value));}catch(error){return el('div',{},createAlert({tone:'warning',message:'This formatted block contains unsupported content and has been left unchanged.'}),sectionPreview(section,value));}
        node.dataset.section=section.id;if(isVirtual)node.dataset.virtual='true';
        editableNodes.push(node);
        scope.listen(node,'focus',()=>{activeEditor=node;savedRange=null;remember();updateControls(controller.snapshot());});
        scope.listen(node,'input',()=>changed(node,()=>readRichText(node)));
        scope.listen(node,'paste',event=>{
            event.preventDefault();if(node.contentEditable!=='true')return;
            const text=event.clipboardData?.getData('text/plain')||'';
            if(!text)return;
            if(text.length>500000){notice('Pasted text is too large. Paste a smaller portion.');return;}
            if(!document.execCommand('insertText',false,text))notice('Paste is unavailable in this browser.');
            changed(node,()=>readRichText(node));
        });
        scope.listen(node,'drop',e=>e.preventDefault());
        scope.listen(node,'click',e=>{if(e.target.closest?.('a'))e.preventDefault();});
        return node;
    }
    function addVirtual(sheet,focus=false){
        if(virtual||!canStructure(doc)||!canEdit(doc)||doc.structure_snapshot.sections.length>=100)return;
        virtual=rich({id:'section-'+crypto.randomUUID(),title:'Document body'},emptyRichText(),true);sheet.append(virtual);
        updateControls(controller.snapshot());if(focus)virtual.focus();
    }
    async function table(section,target,tablesPromise){
        try{
            const tables=await tablesPromise;if(!access.active())return;
            const t=tables.find(x=>x.section_id===section.id);
            if(!t)throw new TypeError('Table not found');
            let generation=0;
            async function go(page=1){
                const token=++generation;loading(target,'Loading table…');
                try{
                    const result=await documentEditorApi.rows(workspaceId,doc,t,page,{signal:scope.signal});
                    if(!access.active()||token!==generation)return;
                    target.replaceChildren(createTable({caption:section.title,rows:result.rows,columns:t.columns.map(c=>({label:c.label||c.title,render:r=>displayValue(Object.hasOwn(r.values,c.id)?r.values[c.id]:null)}))}),pager(result,go,'Table pages'));
                }catch(e){if(access.active()&&token===generation)failure(target,e,()=>go(page));}
            }
            await go();
        }catch(e){if(access.active())target.replaceChildren(createAlert({tone:'warning',message:'Table could not be loaded. Reload to try again.'}));}
    }
    async function navigate(name){
        if(invalid.size){notice('Fix the invalid content or copy it before leaving.');return;}
        if(controller.snapshot().blocked){if(leave()){controller.dispose();invalid.clear();await context.navigate(docLink(context,name,name==='document-detail'?id:undefined));}return;}
        if(await controller.flush()&&access.active())await context.navigate(docLink(context,name,name==='document-detail'?id:undefined));
    }
    function render(record){
        doc=record;controller=createEditorSaveController({record,api:documentEditorApi,workspaceId,signal:scope.signal,active:access.active,canEdit,onState:updateControls});
        top.replaceChildren(heading(doc.title,doc.campaign_name,[badge(doc.status),createButton({label:'Back to documents',variant:'outline',onClick:()=>void navigate('documents')}),createButton({label:'Details & history',variant:'outline',onClick:()=>void navigate('document-detail')})]));
        const sheet=el('article',{className:'cf-editor-paper',attrs:{'aria-label':'Document page'}});
        saveButton=createButton({label:'Save now',onClick:()=>{if(!invalid.size)void controller.flush();}});
        appendButton=createButton({label:'Add text block',variant:'outline',onClick:()=>addVirtual(sheet,true)});
        const controls=el('div',{className:'cf-editor-toolbar',attrs:{role:'group','aria-label':'Document formatting'}},
            group(tool('Undo','↶','undo'),tool('Redo','↷','redo')),
            group(tool('Normal text','¶','formatBlock','p'),tool('Heading 1','H1','formatBlock','h1'),tool('Heading 2','H2','formatBlock','h2')),
            group(tool('Bold','B','bold'),tool('Italic','I','italic'),tool('Underline','U','underline'),tool('Strikethrough','S','strikeThrough')),
            group(tool('Bulleted list','• List','insertUnorderedList'),tool('Numbered list','1. List','insertOrderedList')),
            group(tool('Align left','Left','justifyLeft'),tool('Align center','Center','justifyCenter'),tool('Align right','Right','justifyRight')),
            group(tool('Horizontal rule','—','insertHorizontalRule')));
        host.replaceChildren(el('div',{className:'cf-editor-chrome'},el('div',{className:'cf-editor-statusbar'},status,el('div',{className:'cf-page-actions'},appendButton,saveButton)),controls),sheet);
        const sections=doc.structure_snapshot.sections;
        const tablesPromise=sections.some(s=>s.type==='table')?documentEditorApi.tables(workspaceId,doc,{signal:scope.signal}):null;
        for(const s of sections){
            const value=doc.content.sections[s.id],body=el('section',{className:'cf-editor-section'});
            if(s.type==='rich_text'){
                if(s.title!=='Document body')body.append(el('h2',{text:s.title}));
                body.append(rich(s,value));
            }else if(s.type==='plain_text'){
                body.append(el('h2',{text:s.title}),plain(s,value));
            }else if(s.type==='table'){
                const target=el('div',{className:'cf-editor-table'});body.append(el('h2',{text:s.title}),target);void table(s,target,tablesPromise);
            }else body.append(el('h2',{text:s.title}),sectionPreview(s,value));
            sheet.append(body);
        }
        if(!sections.length){
            if(canEdit(doc)&&canStructure(doc))addVirtual(sheet);
            else sheet.append(el('p',{className:'cf-muted',text:'This document is empty.'}));
        }
        updateControls(controller.snapshot());
    }
    async function load(){
        if(!access.active())return;
        loading(host,'Opening document…');
        try{await scope.runLatest('editor',signal=>documentApi.detail(workspaceId,id,{signal}),record=>{
            if(!access.active())return;
            if(record.is_archived&&!access.canManage)throw Object.assign(new Error('Archived document'),{status:404});
            render(record);
        });}catch(e){if(access.active())failure(host,e,load);}
    }
    void load();
}
