export default function LoadingSkeleton({ rows = 4, variant = "row" }) {
  const items = Array.from({ length: rows }, (_, idx) => idx);
  const heightClass = variant === "card" ? "h-24" : "h-12";

  return (
    <div className="space-y-2 py-1" aria-busy="true">
      {items.map((idx) => (
        <div
          key={idx}
          className={`${heightClass} animate-pulse rounded-xl bg-slate-100`}
        />
      ))}
    </div>
  );
}
