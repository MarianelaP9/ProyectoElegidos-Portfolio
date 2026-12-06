import { RouterProvider } from 'react-router-dom'
import { router } from './app/router'
import './content.css'

function App() {
  return <RouterProvider router={router} />
}

export default App
