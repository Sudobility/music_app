/**
 * The credit store, as it appears on its own page.
 *
 * Data, copy and callbacks all come from `useCreditStore`, which the paywall
 * modal shares — so the two cannot drift apart in what a credit is called or
 * what a package costs.
 */
import { useLocation } from 'react-router-dom';
import {
  CreditStorePage,
  creditCheckoutProps,
  useCheckoutRequest,
} from '@sudobility/consumables_pages';
import { useCreditStore } from '@/features/credits/useCreditStore';

export function CreditStore() {
  // A buyer sent here by the Windows app (`/:lang/checkout` forwards its
  // query): the package they chose there is outlined. Nothing is bought.
  const request = useCheckoutRequest(useLocation());
  return <CreditStorePage {...useCreditStore()} {...creditCheckoutProps(request)} />;
}
