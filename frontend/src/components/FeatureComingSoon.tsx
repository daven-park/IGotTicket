export default function FeatureComingSoon({ title, description }: { title: string; description: string }) {
  return (
    <div className="mx-auto flex max-w-3xl flex-col items-center justify-center px-4 py-32 text-center">
      <p className="mb-3 text-xs font-bold uppercase tracking-widest text-amber-500">Coming soon</p>
      <h1 className="mb-3 font-display text-3xl font-bold text-zinc-900 dark:text-white">{title}</h1>
      <p className="text-sm text-zinc-500">{description}</p>
    </div>
  );
}
