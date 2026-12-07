import type { Metadata } from 'next';
import Link from 'next/link';
import styles from './page.module.css';

export const metadata: Metadata = {
  title: 'About the creator — Hisaab',
  description: 'Meet RUPANSHU KUMAR, the creator and owner of Hisaab.',
};

export default function AboutPage() {
  return (
    <main className={styles.page}>
      <div className={styles.wrap}>
        <nav className={styles.nav} aria-label="About page navigation">
          <Link href="/" className={styles.brand}>
            hisaab<span>.</span>
          </Link>
          <Link href="/">
            Back to the map <span aria-hidden="true">↗</span>
          </Link>
        </nav>
        <article className={styles.card}>
          <p className={styles.eyebrow}>THE PERSON BEHIND HISAAB</p>
          <h1>A clearer view of public development.</h1>
          <p className={styles.intro}>
            Hisaab brings public development records and places together, helping people explore the
            evidence and ask better questions.
          </p>
          <section className={styles.creator} aria-labelledby="creator-name">
            <div className={styles.monogram} aria-hidden="true">
              RK
            </div>
            <div>
              <p className={styles.eyebrow}>CREATOR &amp; OWNER</p>
              <h2 id="creator-name">RUPANSHU KUMAR</h2>
              <p>The person who built and operates Hisaab.</p>
            </div>
          </section>
          <section className={styles.section} aria-labelledby="why-heading">
            <h2 id="why-heading">Why I built Hisaab</h2>
            <p>
              I built Hisaab to make public development information easier to explore and
              understand. The aim is to help people see available records in their geographic
              context, inspect original sources, and identify where more information is needed.
            </p>
          </section>
          <section className={styles.section} aria-labelledby="ownership-heading">
            <h2 id="ownership-heading">Website ownership</h2>
            <p>
              Hisaab is an independent project created, owned and operated by RUPANSHU KUMAR. This
              is the legal name of the individual behind this website.
            </p>
          </section>
          <p className={styles.note}>
            Hisaab is under development. Archived asset locations do not, by themselves, establish
            project funding or payments. Missing records remain unknown.
          </p>
          <Link className={styles.cta} href="/">
            Explore Hisaab <span aria-hidden="true">→</span>
          </Link>
        </article>
        <footer className={styles.footer}>Hisaab · Created by RUPANSHU KUMAR</footer>
      </div>
    </main>
  );
}
