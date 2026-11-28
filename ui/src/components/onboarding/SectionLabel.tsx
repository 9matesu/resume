export function SectionLabel({ index, title }: { index: string; title: string }) {
  return (
    <div className="flex items-center gap-2 mb-3">
      <span className="brutal-tag brutal-tag-black">{index}</span>
      <h2 className="text-xs font-bold uppercase tracking-wider">{title}</h2>
    </div>
  );
}
