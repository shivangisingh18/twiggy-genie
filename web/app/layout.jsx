import "@fontsource-variable/dm-sans";
import "@fontsource/fraunces/latin-600.css";
import "@fontsource/fraunces/latin-600-italic.css";
import "./globals.css";
export const metadata = {
  title: "Twiggy Genie · Food ordering",
  description: "Discover nearby kitchens and order with Genie.",
};
export default function Layout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
