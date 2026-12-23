import Icon, { type IconName } from "@/components/Icon";
import styles from "./home.module.css";

type CardHeadingProps = { id: string; icon: IconName; title: string; subtitle: string };

// A home card's icon, title and one-line description.
export default function CardHeading({ id, icon, title, subtitle }: CardHeadingProps) {
  return (
    <header className={styles.cardHeading}>
      <span className={styles.cardIcon}>
        <Icon name={icon} size={22} />
      </span>
      <div>
        <h2 id={id}>{title}</h2>
        <p>{subtitle}</p>
      </div>
    </header>
  );
}
