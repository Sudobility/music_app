/**
 * `/:lang/checkout?kind=credits&workspace=…&package=…&offering=…`: where the
 * Windows app sends a buyer (`@sudobility/payments` builds the address).
 *
 * It sells nothing itself. It sends the buyer on to the credit store with the
 * same query, and the store does the rest the way it always has:
 *
 * - signed out, the store's own gate asks for sign-in over the page and the
 *   address (query included) stays put, so the request survives it;
 * - `workspace` is read by `CreditsPage`, which makes it the current
 *   workspace, or keeps the store closed for a workspace the account is not
 *   in. That is the mechanism behind the older link, `/:lang/credits?workspace=…`,
 *   which installed apps still open and which keeps working unchanged;
 * - `package` / `offering` outline that package. Nothing is bought by
 *   arriving: the buyer presses Buy.
 *
 * Anything that is not a credit checkout request goes to the home page.
 */
import { useLocation, useNavigate } from 'react-router-dom';
import { CheckoutRoute } from '@sudobility/consumables_pages';

export function CheckoutPage() {
  const location = useLocation();
  const navigate = useNavigate();
  return (
    <CheckoutRoute
      location={location}
      creditsPath="credits"
      navigate={(path) => navigate(path, { replace: true })}
    />
  );
}
