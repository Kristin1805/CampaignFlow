import api from './api.js';
import { requireId } from './organizations.js';
import { checkedMember } from '../utils/organization-data.js';
import { TASK_STATUSES,checkedTask,checkedPage,pageQuery,taskListQuery,taskPayload,checkedSkill,checkedStatusResult,checkedComment,commentPayload,checkedHistory,checkedActivity,checkedDependency,checkedDependencies,dependencyPayload } from '../utils/task-data.js';
const workspace=id=>'workspaces/'+requireId(id)+'/';
const collection=(id,campaign)=>workspace(id)+'campaigns/'+requireId(campaign)+'/tasks/';
const detail=(id,task)=>workspace(id)+'tasks/'+requireId(task)+'/';
const sub=(id,task,segment)=>detail(id,task)+segment+'/';
export function createTaskApi(client=api){
    const noContent=async request=>{if(await request!==null)throw new TypeError('Unconfirmed deletion');};
    return Object.freeze({
        async list(id,campaign,filters={},options={}){
            const query=taskListQuery(filters);return checkedPage(await client.get(collection(id,campaign),{...options,query}),query.page,row=>{
                const task=checkedTask(row,campaign);if(query.skill&&task.required_skill_code!==query.skill)throw new TypeError('Unexpected skill filter result');return task;
            });
        },
        async detail(id,campaign,task,options={}){return checkedTask(await client.get(detail(id,task),options),campaign,task);},
        async create(id,campaign,values,options={}){
            const result=checkedTask(await client.post(collection(id,campaign),taskPayload(values),options),campaign);
            if(result.status!=='backlog')throw new TypeError('Unexpected new task status');return result;
        },
        async update(id,campaign,task,values,options={}){return checkedTask(await client.patch(detail(id,task),taskPayload(values,{partial:true}),options),campaign,task);},
        async changeStatus(id,task,status,options={}){
            if(!TASK_STATUSES.includes(status)||['in_review','approved','changes_requested'].includes(status))throw new TypeError('Approval status requires Approval API');
            return checkedStatusResult(await client.patch(sub(id,task,'status'),{status},options),task,status);
        },
        delete:(id,task,options={})=>noContent(client.delete(detail(id,task),options)),
        async members(id,page=1,options={}){return checkedPage(await client.get(workspace(id)+'members/',{...options,query:pageQuery(page)}),page,row=>checkedMember(row,id));},
        async member(id,member,options={}){const result=checkedMember(await client.get(workspace(id)+'members/'+requireId(member)+'/',options),id);if(result.id!==member)throw new TypeError('Unexpected member');return result;},
        async skills(page=1,options={}){return checkedPage(await client.get('skills/',{...options,query:pageQuery(page)}),page,checkedSkill);},
        async history(id,task,options={}){return checkedHistory(await client.get(sub(id,task,'status-history'),options),task);},
        async activity(id,task,page=1,options={}){return checkedPage(await client.get(sub(id,task,'activity'),{...options,query:pageQuery(page)}),page,row=>checkedActivity(row,task));},
        async comments(id,task,page=1,options={}){return checkedPage(await client.get(sub(id,task,'comments'),{...options,query:pageQuery(page)}),page,row=>checkedComment(row,task));},
        async createComment(id,task,content,options={}){return checkedComment(await client.post(sub(id,task,'comments'),commentPayload(content),options),task);},
        async updateComment(id,task,comment,content,options={}){const result=checkedComment(await client.patch(sub(id,task,'comments')+requireId(comment)+'/',commentPayload(content),options),task);if(result.id!==comment)throw new TypeError('Unexpected comment');return result;},
        deleteComment:(id,task,comment,options={})=>noContent(client.delete(sub(id,task,'comments')+requireId(comment)+'/',options)),
        async dependencies(id,task,options={}){return checkedDependencies(await client.get(sub(id,task,'dependencies'),options),task);},
        async addDependency(id,task,target,lag,options={}){
            const result=checkedDependency(await client.post(sub(id,task,'dependencies'),dependencyPayload(task,target,lag),options),task);
            if(result.depends_on_task_id!==target)throw new TypeError('Unexpected prerequisite');return result;
        },
        removeDependency:(id,task,dep,options={})=>noContent(client.delete(sub(id,task,'dependencies')+requireId(dep)+'/',options))
    });
}
export const taskApi=createTaskApi();
