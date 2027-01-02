/**
 * `/:lang/checkout`: where the Windows app sends a buyer.
 *
 * The route forwards to the credit store with the same query, and the store
 * applies it as it always has: the workspace through `CreditsPage`'s own
 * `?workspace=` handling (which the older `/:lang/credits?workspace=…` link
 * still uses), the package by outlining it. Arriving buys nothing.
 */
import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { CheckoutPage } from './CheckoutPage';
import { CreditsPage } from './CreditsPage';

const hooks = {
  useCurrentEntityOptional: vi.fn(),
  purchase: vi.fn(),
};

vi.mock('@sudobility/entity_client', () => ({
  useCurrentEntityOptional: () => hooks.useCurrentEntityOptional() as unknown,
}));

vi.mock('@sudobility/consumables_client', () => ({
  useBalance: () => ({ balance: 96, isLoading: false, error: null }),
  useConsumableProducts: () => ({
    packages: [
      {
        packageId: 'default::p10',
        storePackageId: 'p10',
        offeringId: 'default',
        productId: 'moosiac_credits_1000',
        title: '1,000 credits',
        description: null,
        credits: 1000,
        price: 10,
        priceString: '$10.00',
        currencyCode: 'USD',
      },
      {
        packageId: 'default::p50',
        storePackageId: 'p50',
        offeringId: 'default',
        productId: 'moosiac_credits_5000',
        title: '5,000 credits',
        description: null,
        credits: 5000,
        price: 50,
        priceString: '$50.00',
        currencyCode: 'USD',
      },
    ],
    isLoading: false,
    error: null,
  }),
  usePurchaseCredits: () => ({ purchase: hooks.purchase, isPurchasing: false, error: null }),
}));

vi.mock('@/features/credits/CreditCouponsPage', () => ({
  CreditCouponsPage: () => <p>coupon form</p>,
}));

vi.mock('@/app/AuthContext', () => ({
  useAuth: () => ({ user: { uid: 'u1', email: 'a@b.c', displayName: null } }),
}));

function Address() {
  const location = useLocation();
  return <p data-testid="address">{location.pathname + location.search}</p>;
}

function open(path: string) {
  hooks.purchase.mockReset();
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Address />
      <Routes>
        <Route path="/:lang" element={<p>home page</p>} />
        <Route path="/:lang/checkout" element={<CheckoutPage />} />
        <Route path="/:lang/credits" element={<CreditsPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

const address = () => screen.getByTestId('address').textContent;

/** The card a price is printed on. */
const cardOf = (price: string) => screen.getByText(price).closest('[class*="shadow-sm"]');

describe('the checkout route', () => {
  it('opens the credit store on the package, in the workspace, and buys nothing', async () => {
    hooks.useCurrentEntityOptional.mockReturnValue({
      entities: [{ id: 'personal' }, { id: 'team' }],
      currentEntityId: 'team',
      selectEntityById: vi.fn(),
    });
    open('/zh-hant/checkout?kind=credits&workspace=team&package=p10&offering=default');
    await waitFor(() =>
      expect(address()).toBe(
        '/zh-hant/credits?kind=credits&workspace=team&package=p10&offering=default',
      ),
    );
    expect(await screen.findByText('$10.00')).toBeInTheDocument();
    // The package chosen in the app is the outlined one; the other is not.
    expect(cardOf('$10.00')?.className).toContain('border-primary');
    expect(cardOf('$50.00')?.className).not.toContain('border-primary');
    expect(hooks.purchase).not.toHaveBeenCalled();
  });

  it('makes the workspace in the link the current one before selling', async () => {
    const selectEntityById = vi.fn();
    hooks.useCurrentEntityOptional.mockReturnValue({
      entities: [{ id: 'personal' }, { id: 'team' }],
      currentEntityId: 'personal',
      selectEntityById,
    });
    open('/en/checkout?kind=credits&workspace=team&package=p10&offering=default');
    await waitFor(() => expect(selectEntityById).toHaveBeenCalledWith('team'));
    // Not sold to the workspace that happened to be open.
    expect(screen.queryByText('$10.00')).toBeNull();
  });

  it('keeps the store closed for a workspace outside the account', async () => {
    hooks.useCurrentEntityOptional.mockReturnValue({
      entities: [{ id: 'personal' }],
      currentEntityId: 'personal',
    });
    open('/en/checkout?kind=credits&workspace=other&package=p10&offering=default');
    expect(await screen.findByRole('status')).toHaveTextContent('has access to this workspace');
    expect(screen.queryByText('$10.00')).toBeNull();
  });

  it('opens the store with nothing outlined when the link names no workspace', async () => {
    hooks.useCurrentEntityOptional.mockReturnValue(null);
    open('/en/checkout?kind=credits&package=p50');
    await waitFor(() => expect(address()).toBe('/en/credits?kind=credits&package=p50'));
    expect(cardOf('$50.00')?.className).toContain('border-primary');
    expect(cardOf('$10.00')?.className).not.toContain('border-primary');
  });

  it.each([
    ['no request at all', '/en/checkout'],
    ['a subscription, which this app does not sell', '/en/checkout?kind=subscription&package=p10'],
    ['an id that is not one', '/en/checkout?kind=credits&package=p%2010'],
  ])('goes home for %s', async (_name, path) => {
    hooks.useCurrentEntityOptional.mockReturnValue(null);
    open(path);
    expect(await screen.findByText('home page')).toBeInTheDocument();
    expect(address()).toBe('/en');
  });
});

describe('the older Windows link, /:lang/credits?workspace=…', () => {
  it('still opens the store in that workspace, with nothing outlined', () => {
    hooks.useCurrentEntityOptional.mockReturnValue({
      entities: [{ id: 'team' }],
      currentEntityId: 'team',
      selectEntityById: vi.fn(),
    });
    open('/en/credits?workspace=team');
    expect(screen.getByText('$10.00')).toBeInTheDocument();
    expect(cardOf('$10.00')?.className).not.toContain('border-primary');
    expect(cardOf('$50.00')?.className).not.toContain('border-primary');
  });
});
