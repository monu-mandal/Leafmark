import './globals.css';
export const metadata={title:'Leafmark — Stories worth finding',description:'Discover stories, keep your reading shelf, and write your next book.'};
export default function RootLayout({children}){
  return <html lang="en"><body>{children}</body></html>;
}
