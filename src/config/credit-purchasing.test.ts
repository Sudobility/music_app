/**
 * The purchasing half of credits, wired through the shared payment layer
 * (`@sudobility/consumables_pages` → `@sudobility/payments`) with only the
 * web SDK stubbed: the build's key reaches RevenueCat Web Billing, the
 * signed-in user becomes its customer, and a build with no key sells nothing
 * without touching the SDK.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { resetPaymentsForTests } from '@sudobility/payments';

const sdk = vi.hoisted(() => {
  const instance = {
    getOfferings: vi.fn(async () => ({
      all: {
        default: {
          identifier: 'default',
          metadata: null,
          availablePackages: [
            {
              identifier: '$rc_1000',
              webBillingProduct: {
                identifier: 'moosiac_credits_1000',
                title: '1,000 credits',
                description: null,
                currentPrice: {
                  amountMicros: 10_000_000,
                  currency: 'USD',
                  formattedPrice: '$10.00',
                },
                productType: 'consumable',
              },
            },
          ],
        },
      },
      current: null,
    })),
    setAttributes: vi.fn(async () => undefined),
    close: vi.fn(),
  };
  return {
    instance,
    configure: vi.fn<(options: { apiKey: string; appUserId: string }) => typeof instance>(
      () => instance,
    ),
  };
});

vi.mock('@revenuecat/purchases-js', () => ({
  Purchases: {
    configure: sdk.configure,
    generateRevenueCatAnonymousAppUserId: () => '$RCAnonymousID:test',
  },
}));

import { creditPurchasing } from '@/config/initialize';

afterEach(() => {
  resetPaymentsForTests();
  sdk.configure.mockClear();
  sdk.instance.setAttributes.mockClear();
});

describe('creditPurchasing', () => {
  it('reads the catalog from Web Billing with the build’s key', async () => {
    const adapter = creditPurchasing('rcb_web_key');
    // Nothing is loaded until the store is first asked.
    expect(sdk.configure).not.toHaveBeenCalled();
    const { all } = await adapter.getOfferings();
    expect(sdk.configure).toHaveBeenCalledTimes(1);
    expect(sdk.configure.mock.calls[0][0].apiKey).toBe('rcb_web_key');
    expect(all.default.packages).toEqual([
      expect.objectContaining({
        packageId: '$rc_1000',
        productId: 'moosiac_credits_1000',
        priceString: '$10.00',
        currencyCode: 'USD',
      }),
    ]);
  });

  it('makes the signed-in user the Web Billing customer, and forgets them on sign-out', async () => {
    const adapter = creditPurchasing('rcb_web_key');
    await adapter.setUserId?.('uid-1', 'a@b.c');
    expect(sdk.configure).toHaveBeenLastCalledWith({ apiKey: 'rcb_web_key', appUserId: 'uid-1' });
    expect(sdk.instance.setAttributes).toHaveBeenCalledWith({ email: 'a@b.c' });
    await adapter.setUserId?.(undefined);
    // Signed out, the catalog is read as an anonymous visitor again.
    await adapter.getOfferings();
    expect(sdk.configure.mock.lastCall?.[0].appUserId).toBe('$RCAnonymousID:test');
  });

  it('sells nothing, and loads nothing, in a build with no key', async () => {
    for (const key of [undefined, '']) {
      const adapter = creditPurchasing(key);
      await expect(adapter.getOfferings()).resolves.toEqual({ all: {} });
      await expect(adapter.purchase({ packageId: 'p', offeringId: 'o' })).rejects.toThrow(
        'Purchasing is not configured in this build.',
      );
    }
    expect(sdk.configure).not.toHaveBeenCalled();
  });
});
