import { el,uiId } from '../../utils/ui-dom.js';
import { createPageScope } from '../../core/page-lifecycle.js';
import { createButton,createInput,createBadge } from '../../components/ui.js';
import { campaignTimestampLabel,utcInputValue } from '../../utils/campaign-data.js';
import { TASK_PRIORITIES,allowedTaskTransitions,taskStatusLabel,taskStatusTone,priorityLabel,priorityTone,memberLabel } from '../../utils/task-data.js';
import { inlineTaskChange,inlineTaskFields } from '../../utils/task-inline-data.js';
import { taskApi } from '../../services/tasks.js';
import { createReferencePicker } from './reference-picker.js';

const labels=Object.freeze({status:'Status',priority:'Priority',assignee_id:'Assignee',due_at:'Due date',estimated_hours:'Estimated hours',actual_hours:'Actual hours'});
const fallbackMember=id=>'Member · '+id;
export function taskAssigneeLabel(row,members){return row.assignee_id?(members.get(row.assignee_id)||fallbackMember(row.assignee_id)):'Unassigned';}
const shortMember=text=>text.replace(/([0-9a-f]{8})-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i,'$1…');

function choiceControl(row,field,values,labelFor,tone,onChoose){
    const select=el('select',{className:'cf-task-quick-select cf-task-quick-select--'+tone(row[field]),attrs:{'aria-label':labels[field]+' for '+row.title}},
        [row[field],...values.filter(value=>value!==row[field])].map(value=>el('option',{text:labelFor(value),attrs:{value}})));
    select.value=row[field];select.addEventListener('change',()=>{
        const value=select.value;select.value=row[field];
        if(value!==row[field])onChoose(value,select);
    });return select;
}
function editButton(row,field,text,onOpen){
    const button=el('button',{className:'cf-task-quick-button'+(field==='assignee_id'?' cf-task-quick-assignee':''),attrs:{type:'button','aria-label':'Edit '+labels[field].toLowerCase()+' for '+row.title,'aria-haspopup':'dialog','aria-expanded':'false',title:text}},
        el('span',{className:'cf-task-quick-value',text:field==='assignee_id'?shortMember(text):text}),el('span',{className:'cf-task-quick-chevron',attrs:{'aria-hidden':'true'},text:'⌄'}));
    button.addEventListener('click',()=>onOpen(button));return button;
}

// An anchored, keyboard-accessible editor portal. It sits outside the scrolling table
// so choices on the right/bottom of the list aren't clipped. One editor at a time.
export function createInlineTaskEditor({access,members,onSave,isLocked}){
    let current=null;
    const cleanup=access.scope.onCleanup(()=>close({restoreFocus:false}));
    function close({restoreFocus=true}={}){
        if(!current)return;
        const {panel,trigger,scope}=current;current=null;
        scope.dispose();panel.remove();trigger.setAttribute('aria-expanded','false');
        if(restoreFocus&&access.active()&&trigger.isConnected&&!trigger.disabled)trigger.focus();
    }
    function position(panel,trigger){
        const edge=12,rect=trigger.getBoundingClientRect(),width=Math.min(380,window.innerWidth-edge*2);
        panel.style.width=width+'px';
        const below=window.innerHeight-rect.bottom-edge,above=rect.top-edge;
        const useBelow=below>=Math.min(panel.scrollHeight,290)||below>=above;
        const height=Math.min(Math.max(100,useBelow?below:above),window.innerHeight-edge*2);
        panel.style.maxHeight=height+'px';
        const left=Math.max(edge,Math.min(rect.left,window.innerWidth-width-edge));
        const top=useBelow?Math.min(rect.bottom+5,window.innerHeight-edge-panel.offsetHeight):Math.max(edge,rect.top-panel.offsetHeight-5);
        panel.style.left=left+'px';panel.style.top=Math.max(edge,top)+'px';
    }
    function open(row,field,trigger){
        if(!access.active()||isLocked()||!inlineTaskFields(access,row)[field])return;
        if(current?.trigger===trigger){close();return;}
        close({restoreFocus:false});
        const scope=createPageScope(),editorAccess={...access,scope,active:()=>access.active()&&scope.active()};
        const id=uiId('cf-inline-task'),title=el('h3',{text:'Edit '+labels[field].toLowerCase(),attrs:{id}});
        const panel=el('section',{className:'cf-task-quick-editor',attrs:{role:'dialog','aria-labelledby':id,tabindex:'-1'}},el('div',{className:'cf-task-quick-head'},title,
            createButton({label:'Close editor',iconOnly:true,icon:'×',variant:'ghost',onClick:()=>close()})));
        const error=el('p',{className:'cf-field__error',attrs:{role:'alert',hidden:true}});
        const setError=message=>{error.hidden=!message;error.textContent=message||'';};
        let picker=null,input=null,getRaw;
        if(field==='assignee_id'){
            picker=createReferencePicker({access:editorAccess,key:'inline_assignee',label:'Assignee',emptyLabel:'Unassigned',initialId:row.assignee_id,initialLabel:taskAssigneeLabel(row,members),
                loadPage:(page,signal)=>taskApi.members(access.workspaceId,page,{signal}),labelFor:member=>memberLabel(member,access.userId),accept:member=>member.role!=='guest'});
            getRaw=()=>picker.getValue();
        }else if(field==='due_at'){
            input=createInput({label:'Due date and time (UTC)',name:'due_at',type:'datetime-local',step:1,value:utcInputValue(row.due_at),hint:'Leave empty to remove the deadline.'});
            getRaw=()=>{if(input.control.validity.badInput)throw new TypeError('Enter a valid deadline.');return input.control.value;};
        }else{
            input=createInput({label:labels[field],name:field,type:'text',value:row[field],maxLength:32,hint:'Non-negative hours, up to 2 decimal places.'});input.control.inputMode='decimal';
            getRaw=()=>input.control.value;
        }
        const save=createButton({label:'Save',type:'submit'}),cancel=createButton({label:'Cancel',variant:'ghost',onClick:()=>close()});
        const form=el('form',{className:'cf-task-quick-form',attrs:{novalidate:true}},picker?.element||input.element,error,el('div',{className:'cf-page-actions'},save,cancel));
        panel.append(form);document.body.append(panel);current={panel,scope,trigger};
        trigger.setAttribute('aria-expanded','true');position(panel,trigger);
        // Resize after choices load, and keep the portal within the viewport.
        if(typeof ResizeObserver==='function'){const observer=new ResizeObserver(()=>{if(editorAccess.active()&&trigger.isConnected)position(panel,trigger);});observer.observe(panel);scope.onCleanup(()=>observer.disconnect());}
        scope.listen(form,'submit',event=>{
            event.preventDefault();if(!editorAccess.active()||isLocked())return;
            setError(null);
            try{
                const raw=getRaw();
                if(picker&&raw!==row.assignee_id&&!picker.isVerified())throw new TypeError('Choose a verified member of this agency.');
                const change=inlineTaskChange(access,row,field,raw);
                const memberText=picker?.getSelectedLabel();
                if(!change){close();return;}
                close({restoreFocus:false});
                void onSave(row.id,field,raw,{memberText,trigger});
            }catch{setError(field==='due_at'?'Enter a valid UTC deadline.':field==='assignee_id'?'Select a verified agency member.':'Enter non-negative hours with up to 8 whole digits and 2 decimals.');}
        });
        scope.listen(document,'pointerdown',event=>{if(!panel.contains(event.target)&&!trigger.contains(event.target))close({restoreFocus:false});},true);
        scope.listen(document,'focusin',event=>{if(!panel.contains(event.target)&&!trigger.contains(event.target))close({restoreFocus:false});});
        scope.listen(document,'keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();close();}},true);
        scope.listen(window,'resize',()=>close({restoreFocus:false}));
        scope.listen(document,'scroll',event=>{if(!panel.contains(event.target))close({restoreFocus:false});},true);
        // The assignee selector may initially be disabled while its page loads.
        if(input)input.control.focus();else panel.focus();
    }
    return {open,close,dispose:()=>{close({restoreFocus:false});cleanup();}};
}

export function createInlineTaskCell({row,field,access,members,editor,onSave,register}){
    const allowed=inlineTaskFields(access,row)[field];
    function track(control){
        control.classList.add('cf-task-quick-control');
        register(control,row.id,field);
        return control;
    }
    if(field==='status'){
        return allowed?track(choiceControl(row,field,allowedTaskTransitions(row.status),taskStatusLabel,taskStatusTone,(raw,trigger)=>void onSave(row.id,field,raw,{trigger}))):createBadge({label:taskStatusLabel(row.status),tone:taskStatusTone(row.status)});
    }
    if(field==='priority'){
        return allowed?track(choiceControl(row,field,TASK_PRIORITIES,priorityLabel,priorityTone,(raw,trigger)=>void onSave(row.id,field,raw,{trigger}))):createBadge({label:priorityLabel(row.priority),tone:priorityTone(row.priority)});
    }
    const value=field==='assignee_id'?taskAssigneeLabel(row,members):field==='due_at'?campaignTimestampLabel(row.due_at,access.timezone):row[field];
    if(!allowed)return el('span',{className:field==='assignee_id'?'cf-task-quick-readonly':'',text:field==='assignee_id'?shortMember(value):value,attrs:field==='assignee_id'?{title:value}:{}});
    return track(editButton(row,field,value,trigger=>editor.open(row,field,trigger)));
}
