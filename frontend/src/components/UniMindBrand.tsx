import styles from "./UniMindBrand.module.css";

export default function UniMindBrand() {
  return (
    <div className={styles.brand}>
      <span className={styles.mark} aria-hidden="true">
        U
      </span>
      <span className={styles.name}>UniMind</span>
    </div>
  );
}
