interface CatalogItem { id: string; kind: string; path: string; url: string; story?: string; name?: string; data?: string; dataLabel?: string }
export const STATIC_PAGES: string[];
export const COMPANION_PAGES: string[];
export function dataProjects<T extends CatalogItem>(catalog: T[]): T[];
export function products<T extends CatalogItem>(catalog: T[]): T[];
export function sitePages(catalog: CatalogItem[]): string[];
export function sourceFile(path: string): string;
export function storyNav<T extends CatalogItem>(catalog: T[], story: string): { current: T; newer: T | null; older: T | null } | null;
