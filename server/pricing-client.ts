interface PrismResource<T> {
  data: T;
  meta: { version: string; schemaVersion: number };
}

// Free edition: the proprietary pricing SDK was removed. Callers use their bundled defaults.
export function pricingClient(_environment: 'dev' | 'prod') {
  return {
    async resource<T>(_id: string, _options: { locale: string; parse: (raw: unknown) => T }): Promise<PrismResource<T>> {
      throw new Error('Remote pricing is not available in the free edition');
    },
  };
}
