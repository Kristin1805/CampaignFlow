import { el } from '../../utils/ui-dom.js';
import { createAlert, createButton, createSpinner } from '../../components/ui.js';
import { scopedPage, organizationError } from '../../utils/organization-data.js';

// Local, bounded list state. Every list belongs to one workspace and one page scope.
export function createPagedSection({ scope, workspaceId, key, fetchPage, parse, renderRows }) {
    const element = el('div', {className:'cf-org-list'});
    let currentPage = 1;
    async function load(page = 1) {
        if (!scope.active()) return;
        currentPage = page;
        element.replaceChildren(createSpinner({label:'Loading…'}));
        try {
            await scope.runLatest(key, async signal => scopedPage(await fetchPage(page, signal),workspaceId,page,parse), result=>{
                const pager=el('div',{className:'cf-org-pagination'},
                    el('span',{className:'cf-muted',text:result.count+' records · Page '+result.page}),
                    el('div',{className:'cf-org-actions'},
                        createButton({label:'Previous',variant:'outline',disabled:!result.previous,onClick:()=>void load(page-1)}),
                        createButton({label:'Next',variant:'outline',disabled:!result.next,onClick:()=>void load(page+1)})));
                element.replaceChildren(renderRows(result.rows),pager);
            });
        } catch(error) {
            scope.commit(()=>element.replaceChildren(createAlert({tone:'danger',message:organizationError(error).message}),
                createButton({label:'Refresh list',variant:'outline',onClick:()=>void load(1)})));
        }
    }
    return {element,load,refresh:()=>load(currentPage)};
}
