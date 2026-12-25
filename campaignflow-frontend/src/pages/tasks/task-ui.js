import { el } from '../../utils/ui-dom.js';
import { createAlert,createButton,createConfirmDialog,createSpinner } from '../../components/ui.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { TASK_PAGE_SIZE,taskError } from '../../utils/task-data.js';
export const taskLink=(context,name,campaignId,taskId,query={})=>context.link(name,{params:{...(campaignId?{campaignId}:{}),...(taskId?{taskId}:{})},query});
export const taskAction=(label,href,variant='outline')=>el('a',{className:'cf-button cf-button--'+variant,text:label,attrs:{href}});
export const taskAnchor=(label,href)=>el('a',{className:'cf-page-link',text:label,attrs:{href}});
export const taskCard=(...children)=>el('section',{className:'cf-page-card cf-task-card'},children);
export const taskHeading=(title,description,actions)=>pageHeading({title,description,actions});
export const taskPage=(...children)=>el('div',{className:'cf-page cf-task-page'},children);
export function taskPager(data,change,label='Pages'){
    return el('nav',{className:'cf-task-pager',attrs:{'aria-label':label}},el('span',{className:'cf-muted',text:data.count+(data.count===1?' record':' records')+' · Page '+data.page}),el('div',{className:'cf-page-actions'},
        createButton({label:'Previous',variant:'outline',disabled:!data.hasPrevious,onClick:()=>void change(data.page-1)}),
        createButton({label:'Next',variant:'outline',disabled:!data.hasNext,onClick:()=>void change(data.page+1)})));
}
export function localPage(rows,page,size=TASK_PAGE_SIZE){return {rows:rows.slice((page-1)*size,page*size),count:rows.length,page,hasNext:page*size<rows.length,hasPrevious:page>1};}
export async function confirmTask(access,options){
    const dialog=createConfirmDialog(options);document.body.append(dialog.element);
    const cleanup=access.scope.onCleanup(()=>dialog.destroy());
    try{return await dialog.open()&&access.active();}finally{cleanup();dialog.destroy();}
}
export function renderFailure(host,error,retry,extra){
    host.replaceChildren(createAlert({tone:'danger',message:taskError(error).message}),el('div',{className:'cf-page-actions'},createButton({label:'Try again',variant:'outline',onClick:()=>void retry()}),extra));
}
export function renderLoading(host,label='Loading…'){host.replaceChildren(createSpinner({label}));}
