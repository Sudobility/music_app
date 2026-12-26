/**
 * Approval page for AI assistants connecting over MCP.
 *
 * `music_api` sends the browser here (`/oauth/authorize?request_id=`) when an
 * MCP client asks to act for a user. The page body and its calls to the API
 * come from `@sudobility/mcp_pages`; this file supplies the app's auth state
 * and its sign-in modal.
 *
 * **The one route outside `/:lang`**, on purpose: the API redirects to one
 * fixed URL, and under the language prefix `oauth` would be validated as a
 * language and redirected, dropping the query string that names the request.
 *
 * Sign-in is the modal (`useSignIn().openSignIn`), never the `/signin` page:
 * the modal closes over this page with the reader signed in, where a page
 * would navigate away and lose the request. It renders signed out — there is
 * no `ProtectedRoute` here, because the package draws its own "sign in to
 * continue" state.
 */
import { useSearchParams } from 'react-router-dom';
import { McpAuthorizePage } from '@sudobility/mcp_pages';
import { useAuth } from '@/app/AuthContext';
import { CONSTANTS } from '@/config/constants';
import { getAppServices } from '@/config/initialize';
import { useSignIn } from '@/features/auth/SignInModal';

export default function OAuthAuthorizePage() {
  const [params] = useSearchParams();
  const { user, loading, signOut } = useAuth();
  const { openSignIn } = useSignIn();

  return (
    <McpAuthorizePage
      apiUrl={CONSTANTS.API_URL}
      requestId={params.get('request_id')}
      productName={CONSTANTS.APP_NAME}
      isSignedIn={!!user}
      isAuthLoading={loading}
      userEmail={user?.email}
      // Asked for at the moment of approval, never held: see `AuthContext`.
      getToken={() => getAppServices().auth.getToken()}
      onSignIn={() => openSignIn()}
      onSwitchAccount={() => void signOut()}
      className="flex min-h-screen items-center justify-center bg-background px-4 py-12 text-foreground"
    />
  );
}
