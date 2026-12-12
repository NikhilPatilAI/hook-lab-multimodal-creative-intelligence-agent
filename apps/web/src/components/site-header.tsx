import Link from "next/link";

import { logoutAction } from "@/app/(auth)/actions";
import { Logo } from "@/components/logo";
import { buttonVariants } from "@/components/ui/button";
import { getToken } from "@/lib/session";

export async function SiteHeader() {
  const signedIn = Boolean(await getToken());
  return (
    <header className="sticky top-3 z-40 px-3 sm:px-5">
      <div className="glass mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 rounded-full pl-4 pr-2 sm:pl-5">
        <Logo />
        <nav aria-label="Main" className="hidden items-center gap-1 text-[15px] font-medium md:flex">
          <Link className={buttonVariants({ variant: "ghost", size: "sm" })} href="/#how">How it works</Link>
          <Link className={buttonVariants({ variant: "ghost", size: "sm" })} href="/#sample">Sample report</Link>
          <Link className={buttonVariants({ variant: "ghost", size: "sm" })} href="/science">Science</Link>
        </nav>
        <div className="flex items-center gap-0.5 sm:gap-1.5">
          {signedIn ? (
            <>
              <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "hidden sm:inline-flex" })} href="/videos">Your videos</Link>
              <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "hidden sm:inline-flex" })} href="/script">Script Doctor</Link>
              <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "hidden lg:inline-flex" })} href="/ledger">Ledger</Link>
              <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "hidden lg:inline-flex" })} href="/arena">Arena</Link>
              <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "hidden lg:inline-flex" })} href="/settings">Settings</Link>
              <form action={logoutAction}>
                <button className={buttonVariants({ variant: "ghost", size: "sm" })} type="submit">Log out</button>
              </form>
              <Link className={buttonVariants({ variant: "ink", size: "sm" })} href="/upload">Upload</Link>
            </>
          ) : (
            <>
              <Link className={buttonVariants({ variant: "ghost", size: "sm", className: "hidden sm:inline-flex" })} href="/login">Log in</Link>
              <Link className={buttonVariants({ variant: "ink", size: "sm" })} href="/signup">Sign up</Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
