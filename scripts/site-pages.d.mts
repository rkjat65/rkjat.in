interface CatalogItem { id: string; kind: string; path: string; url: string; story?: string }
export const STATIC_PAGES: string[];
export function dataProjects<T extends CatalogItem>(catalog: T[]): T[];
export function products<T extends CatalogItem>(catalog: T[]): T[];
export function sitePages(catalog: CatalogItem[]): string[];
export function sourceFile(path: string): string;
