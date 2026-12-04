export default function Header() {
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-white">
      <div className="mx-auto flex h-[72px] max-w-[1180px] items-center px-5 sm:px-8">
        <div>
          <p className="text-[17px] font-semibold tracking-[-0.025em] text-ink">
            InvoiceCheck
          </p>
          <p className="mt-0.5 text-xs text-neutral-500">
            Invoice extraction and verification workspace
          </p>
        </div>
      </div>
    </header>
  );
}
