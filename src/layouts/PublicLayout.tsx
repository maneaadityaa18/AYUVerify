import React from 'react';
import { Outlet, Link } from 'react-router-dom';
import { Leaf, QrCode } from 'lucide-react';

export const PublicLayout: React.FC = () => {
  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-white focus:px-4 focus:py-3 focus:font-semibold focus:text-slate-900 focus:shadow-lg"
      >
        Skip to main content
      </a>
      {/* Header */}
      <header className="sticky top-0 z-40 bg-white border-b border-slate-100 backdrop-blur-md bg-white/95">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2 group">
            <div className="p-2 rounded-xl bg-ayur-green-50 text-ayur-green-600 transition-colors group-hover:bg-ayur-green-100">
              <Leaf className="h-5 w-5" />
            </div>
            <span className="font-bold text-lg tracking-tight text-slate-900">
              Ayur<span className="text-ayur-green-600">Verify</span>
            </span>
          </Link>
          <nav aria-label="Main" className="flex items-center gap-1 sm:gap-4">
            <Link
              to="/scan"
              aria-label="Scan a batch QR code"
              title="Scan a batch QR code"
              className="min-h-11 min-w-11 flex items-center justify-center gap-1 text-xs sm:text-sm font-semibold text-slate-700 hover:text-slate-900 px-2 py-2 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ayur-green-700 rounded-lg"
            >
              <QrCode className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Scan</span>
            </Link>
            <Link
              to="/auth/login"
              className="min-h-11 flex items-center text-xs sm:text-sm font-semibold text-slate-700 hover:text-slate-900 px-2 sm:px-3 py-2 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ayur-green-700 rounded-lg"
            >
              Log In
            </Link>
            <Link
              to="/auth/register"
              className="min-h-11 flex items-center text-xs sm:text-sm font-semibold bg-ayur-green-700 text-white hover:bg-ayur-green-800 px-3 sm:px-4 py-2 rounded-lg shadow-sm transition-all focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ayur-green-800"
            >
              Get Started
            </Link>
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main id="main-content" tabIndex={-1} className="flex-grow focus:outline-none">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="bg-white border-t border-slate-100 py-6">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Leaf className="h-4 w-4 text-ayur-green-600/70" />
            <span>&copy; {new Date().getFullYear()} AyurVerify. All rights reserved.</span>
          </div>
          <div className="flex flex-wrap justify-center gap-4 text-xs text-slate-600">
            <Link to="/public/batch/AYV-2026-00042" className="hover:text-slate-800 underline">
              Demo Batch Lookup
            </Link>
            <span className="text-slate-200">|</span>
            <span className="text-slate-600">SIH 2026 Prototype</span>
          </div>
        </div>
      </footer>
    </div>
  );
};
