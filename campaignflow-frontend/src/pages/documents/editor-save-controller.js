import {sameData} from '../../services/document-editor.js';
// A single write queue; edits made during an in-flight save remain dirty.
export function createEditorSaveController({record,api,workspaceId,signal,active,canEdit,onState=()=>{},delay=1200}){
    let current=record,dirty=new Map(),inflight=null,timer=null,blocked=false,disposed=false,error=null;
    const live=()=>!disposed&&active()&&!signal.aborted;
    const snapshot=()=>({record:current,dirty:dirty.size>0,busy:!!inflight,blocked,error});
    const emit=()=>{if(live())onState(snapshot());};
    function cancelTimer(){clearTimeout(timer);timer=null;}
    function schedule(){cancelTimer();if(live()&&!blocked&&dirty.size&&!inflight)timer=setTimeout(()=>void flush(),delay);}
    function edit(id,value){
        if(!live()||blocked||!canEdit(current))return false;
        // Do not remove a revert while a previous value is in flight.
        if(!inflight&&Object.hasOwn(current.content.sections,id)&&sameData(current.content.sections[id],value))dirty.delete(id);
        else dirty.set(id,value);
        emit();schedule();return true;
    }
    async function flush(){
        cancelTimer();if(!live()||blocked)return false;
        if(inflight){await inflight;return live()&&!blocked&&!dirty.size;}
        if(!dirty.size)return true;
        inflight=Promise.resolve().then(async()=>{
            try{
                while(live()&&dirty.size&&!blocked){
                    if(!canEdit(current))throw Object.assign(new Error('Editing permission changed'),{status:403});
                    const batch=new Map(dirty);
                    for(const id of batch.keys()){
                        if(!Object.hasOwn(current.content.sections,id)){
                            current=await api.addBody(workspaceId,current,id,{signal});
                            if(!live())return;
                            if(!canEdit(current))throw Object.assign(new Error('Editing permission changed'),{status:403});
                        }
                    }
                    const changes=Object.fromEntries([...batch].filter(([id,value])=>!sameData(current.content.sections[id],value)));
                    if(Object.keys(changes).length)current=await api.save(workspaceId,current,changes,{signal});
                    if(!live())return;
                    for(const [id,value] of batch)if(sameData(dirty.get(id),value))dirty.delete(id);
                }
            }catch(e){if(live()){blocked=true;error=e;}}
        });
        emit();await inflight;inflight=null;emit();schedule();return live()&&!blocked&&!dirty.size;
    }
    return Object.freeze({edit,flush,snapshot,dispose(){disposed=true;cancelTimer();dirty.clear();}});
}
