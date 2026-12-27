import { captureInvitationToken } from '../../workspace/invitation-token.js';

// Handles an in-app history navigation to the original email URL. No mutation here.
export function mount({params,navigate}) {
    captureInvitationToken(params.token);
    void navigate('/invitations/accept',{replace:true});
}
