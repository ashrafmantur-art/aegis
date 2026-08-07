# AI Interview Preparation Platform

A comprehensive MERN Stack application for interview preparation and skill assessment.

## Features

### Frontend
- Modern responsive UI with React + Vite
- Beautiful landing page
- User authentication (Login, Register, Forgot Password)
- Dashboard with analytics
- Profile management with photo upload
- Dark/Light mode support
- Interview categories (HR, Frontend, Backend, Full Stack, DSA, SQL, Java, Python, C++, JavaScript)
- Interactive interview sessions with timer
- Real-time score calculation
- Progress tracking with charts
- Leaderboard
- Mobile responsive design

### Backend
- JWT authentication with bcrypt password hashing
- RESTful API with Express.js
- MongoDB database with Mongoose ODM
- User management (CRUD operations)
- Interview and question management
- Result tracking and scoring
- Input validation and error handling
- Protected routes and middleware
- Admin panel for content management

## Tech Stack

### Frontend
- React 18
- Vite
- Tailwind CSS
- React Router v6
- Axios
- Framer Motion
- Chart.js

### Backend
- Node.js
- Express.js
- MongoDB
- Mongoose
- JWT
- bcrypt
- Multer (file uploads)
- dotenv

## Installation

### Prerequisites
- Node.js v16 or higher
- MongoDB
- npm or yarn

### Backend Setup

```bash
cd backend
npm install
cp .env.example .env
# Update .env with your configuration
npm run dev
```

### Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

## Environment Variables

See `.env.example` files in both backend and frontend directories.

## Project Structure

```
ai-interview-platform/
├── backend/
│   ├── config/
│   ├── controllers/
│   ├── middleware/
│   ├── models/
│   ├── routes/
│   ├── utils/
│   ├── .env.example
│   ├── server.js
│   └── package.json
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── context/
│   │   ├── services/
│   │   ├── styles/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   ├── vite.config.js
│   └── package.json
└── README.md
```

## API Documentation

### Authentication Endpoints
- POST `/api/auth/register` - User registration
- POST `/api/auth/login` - User login
- POST `/api/auth/forgot-password` - Password reset
- POST `/api/auth/reset-password` - Update password

### User Endpoints
- GET `/api/users/profile` - Get user profile
- PUT `/api/users/profile` - Update profile
- POST `/api/users/upload-photo` - Upload profile photo
- POST `/api/users/change-password` - Change password

### Interview Endpoints
- GET `/api/interviews` - Get all interviews
- POST `/api/interviews` - Create interview
- GET `/api/interviews/:id` - Get interview details
- PUT `/api/interviews/:id` - Update interview
- DELETE `/api/interviews/:id` - Delete interview

### Category Endpoints
- GET `/api/categories` - Get all categories
- POST `/api/categories` - Create category
- GET `/api/categories/:id` - Get category
- PUT `/api/categories/:id` - Update category
- DELETE `/api/categories/:id` - Delete category

### Question Endpoints
- GET `/api/questions` - Get questions
- POST `/api/questions` - Create question
- GET `/api/questions/:id` - Get question
- PUT `/api/questions/:id` - Update question
- DELETE `/api/questions/:id` - Delete question

### Result Endpoints
- POST `/api/results` - Submit interview result
- GET `/api/results` - Get user results
- GET `/api/results/:id` - Get result details

### Dashboard Endpoints
- GET `/api/dashboard/stats` - Get dashboard statistics
- GET `/api/dashboard/progress` - Get progress data
- GET `/api/dashboard/leaderboard` - Get leaderboard

## Deployment

### Heroku
1. Create Heroku apps for backend and frontend
2. Set environment variables in Heroku dashboard
3. Deploy using Heroku CLI

### Docker
Docker support coming soon

## Security
- Passwords are hashed using bcrypt
- JWT tokens for authentication
- Input validation on all endpoints
- CORS configuration
- Rate limiting
- Protected API routes

## Performance Optimizations
- Lazy loading of components
- Image optimization
- Caching strategies
- Database indexing
- API response pagination

## Contributing
Contributions are welcome! Please follow the coding standards and create feature branches.

## License
MIT

## Author
Your Name
