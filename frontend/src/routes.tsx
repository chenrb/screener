import { createBrowserRouter } from 'react-router-dom';
import { AppLayout } from './components/Layout';
import { RPSResults } from './pages/RPSResults';
import { RSISignals } from './pages/RSISignals';
import { Pullback } from './pages/Pullback';
import { SyncStatus } from './pages/SyncStatus';
import { SyncControl } from './pages/SyncControl';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppLayout />,
    children: [
      {
        index: true,
        element: <RPSResults />,
      },
      {
        path: 'rps',
        element: <RPSResults />,
      },
      {
        path: 'rsi',
        element: <RSISignals />,
      },
      {
        path: 'pullback',
        element: <Pullback />,
      },
      {
        path: 'sync-status',
        element: <SyncStatus />,
      },
      {
        path: 'sync-control',
        element: <SyncControl />,
      },
    ],
  },
]);
