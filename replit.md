# Overview

This is a Discord bot and web application system for tracking university announcements. The system scrapes announcements from a university website, stores them in a database, and automatically posts them to a Discord channel. It includes a Flask web interface for management and monitoring, with real-time announcement tracking and duplicate detection.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Backend Architecture
- **Flask Web Application**: Main web interface built with Flask framework for announcement management and monitoring
- **Discord Bot**: Built with discord.py library for automated announcement posting to Discord channels
- **SQLAlchemy ORM**: Database abstraction layer with declarative models for data persistence
- **Web Scraper**: Custom scraper using BeautifulSoup for extracting announcements from university websites
- **Async Task System**: Background tasks for periodic announcement checking using asyncio and threading

## Database Design
- **SQLite Database**: Primary data storage with SQLAlchemy models
- **Duyuru Model**: Stores announcements with hash-based duplicate detection, Discord message tracking, and categorization
- **Ayarlar Model**: System settings and configuration management
- **JSON Backup**: Additional JSON file storage for posted announcements tracking

## Data Processing
- **Hash-based Deduplication**: SHA256 hashing of announcement content to prevent duplicate postings
- **Content Validation**: Title length validation, keyword filtering, and data sanitization
- **Category Classification**: Automatic categorization of announcements based on content

## Web Interface
- **Bootstrap Frontend**: Responsive web interface with Bootstrap 5 and Font Awesome icons
- **Template System**: Jinja2 templates for dynamic content rendering
- **Admin Panel**: Management interface for monitoring system statistics and configuration
- **Real-time Updates**: JavaScript-based UI updates and keyboard shortcuts

## Configuration Management
- **Environment Variables**: Discord tokens, database URLs, and API endpoints
- **Config Class**: Centralized configuration with default values and validation
- **Admin Access Control**: Discord ID-based admin user management

# External Dependencies

## Discord Integration
- **Discord Bot API**: For posting announcements to Discord channels and user management
- **Discord Webhook**: Real-time message posting with embedded content formatting

## Web Scraping
- **BeautifulSoup4**: HTML parsing for announcement extraction
- **Requests Library**: HTTP client for web scraping with session management and rate limiting

## Database
- **SQLite**: Default database for development (can be configured for PostgreSQL)
- **SQLAlchemy**: ORM for database operations and migrations

## Frontend Libraries
- **Bootstrap 5**: CSS framework for responsive design
- **Font Awesome**: Icon library for UI elements
- **Custom JavaScript**: Client-side functionality and real-time updates

## Python Libraries
- **Flask-SQLAlchemy**: Flask integration for SQLAlchemy ORM
- **Werkzeug**: WSGI utilities and proxy handling for deployment
- **APScheduler**: Advanced Python scheduler for background tasks (mentioned in requirements)

## Development Tools
- **Logging**: Python logging module for debugging and monitoring
- **JSON**: Data serialization for backup and configuration
- **Threading**: Concurrent execution for bot and web server