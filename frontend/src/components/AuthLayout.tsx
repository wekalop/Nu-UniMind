import type { ReactNode } from "react";

import UniMindBrand from "./UniMindBrand";
import styles from "./AuthLayout.module.css";

type AuthLayoutProps = {
  introduction: ReactNode;
  children: ReactNode;
};

export default function AuthLayout({
  introduction,
  children,
}: AuthLayoutProps) {
  return (
    <main className={styles.layout}>
      <div className={styles.introduction}>
        <UniMindBrand />
        {introduction}
      </div>

      <div className={styles.content}>{children}</div>
    </main>
  );
}
