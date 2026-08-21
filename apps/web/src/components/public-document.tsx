import type { ReactNode } from "react";

export interface PublicDocumentSection {
  readonly content: ReactNode;
  readonly id: string;
  readonly title: string;
}

export function PublicDocument({
  description,
  sections,
  title,
}: {
  readonly description: string;
  readonly sections: readonly PublicDocumentSection[];
  readonly title: string;
}) {
  return (
    <main id="main-content" className="content-page public-document shell" tabIndex={-1}>
      <header className="content-page-header public-document-header">
        <h1>{title}</h1>
        <p>{description}</p>
        <p className="document-meta">Last updated 19 August 2026 · Public-beta release document</p>
      </header>

      <div className="public-document-layout">
        <aside className="document-index">
          <h2>On this page</h2>
          <nav aria-label={`${title} sections`}>
            {sections.map((section) => (
              <a href={`#${section.id}`} key={section.id}>
                {section.title}
              </a>
            ))}
          </nav>
        </aside>

        <article className="document-body">
          {sections.map((section) => (
            <section aria-labelledby={`${section.id}-title`} id={section.id} key={section.id}>
              <h2 id={`${section.id}-title`}>{section.title}</h2>
              {section.content}
            </section>
          ))}
        </article>
      </div>
    </main>
  );
}

export function DocumentTable({
  columns,
  rows,
}: {
  readonly columns: readonly string[];
  readonly rows: readonly (readonly ReactNode[])[];
}) {
  const accessibleLabel = `${columns.join(" and ")} table; scroll horizontally for more columns`;

  return (
    <div aria-label={accessibleLabel} className="document-table-wrap" role="region" tabIndex={0}>
      <table className="document-table">
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column} scope="col">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((cell, cellIndex) =>
                cellIndex === 0 ? (
                  <th key={cellIndex} scope="row">
                    {cell}
                  </th>
                ) : (
                  <td key={cellIndex}>{cell}</td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
