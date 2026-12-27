// Download only the verified blob with a trusted, validated filename. Never open
// uploaded HTML/image content in the application and never use a public media URL.
export function saveAttachmentBlob(blob,filename,scope,{doc=document,urlApi=URL,delay=1500}={}){
    if(!scope.active())return false;
    const url=urlApi.createObjectURL(blob);
    let timer=null,removeCleanup=()=>{},released=false;
    const release=()=>{if(released)return;released=true;clearTimeout(timer);urlApi.revokeObjectURL(url);removeCleanup();};
    removeCleanup=scope.onCleanup(release);
    const anchor=doc.createElement('a');
    anchor.href=url;anchor.download=filename;anchor.hidden=true;anchor.rel='noopener';
    try{doc.body.append(anchor);anchor.click();timer=setTimeout(release,delay);return true;}
    catch(error){release();throw error;}
    finally{anchor.remove();}
}
