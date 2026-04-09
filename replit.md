# Google Scholar Author Research Tool

## Overview

This is a Flask-based web application that allows users to search for academic authors on Google Scholar and analyze their research profiles. The application provides comprehensive author information including publication lists, citation metrics, and AI-powered analysis of research impact and patterns. Users can search by author name (with optional institution filtering) and download detailed reports in various formats.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: Flask with Jinja2 templating engine
- **UI Components**: Bootstrap 5 with dark theme for responsive design
- **Icons**: Feather Icons for consistent iconography
- **Templates**: Modular template structure with base template inheritance
- **Features**: Search forms, results display, file download capabilities, and responsive cards layout

### Backend Architecture
- **Web Framework**: Flask application with route-based URL handling
- **Core Logic**: Centralized in `GoogleScholarResearcher` class for API interactions
- **Data Processing**: JSON-based data handling and text report generation
- **File Management**: Dynamic file generation and download functionality
- **Logging**: Built-in Python logging for debugging and monitoring

### Data Sources and APIs
- **Primary Search**: ScrapingDog API for Google Scholar data extraction
- **Fallback Search**: SerpAPI for additional Google Scholar access
- **AI Analysis**: Anthropic Claude AI for research impact analysis and citation pattern evaluation
- **Name Matching**: Custom algorithm for fuzzy name matching to improve search accuracy

### Report Generation
- **Format**: Plain text reports with structured sections
- **Content**: Author metrics, publication lists, citation data, and AI-generated insights
- **Organization**: Hierarchical information presentation with clear section headers
- **Export**: File download system for saving research data

## External Dependencies

### Third-Party APIs
- **ScrapingDog API**: Primary service for Google Scholar data scraping with fallback API key
- **SerpAPI**: Secondary Google Scholar data source with dedicated API integration
- **Anthropic AI**: Claude model integration for intelligent research analysis and impact assessment

### Frontend Libraries
- **Bootstrap 5**: CSS framework with dark theme specifically designed for Replit
- **Feather Icons**: Lightweight icon library for UI elements
- **CDN Delivery**: External hosting for CSS and JavaScript dependencies

### Python Libraries
- **Flask**: Core web framework for application structure
- **Requests**: HTTP client for API communication
- **SerpAPI Python Client**: Official SDK for SerpAPI integration
- **Anthropic Python SDK**: Official client for Claude AI API access

### Environment Configuration
- **API Keys**: Environment variable-based configuration with hardcoded fallbacks
- **Logging**: Python's built-in logging system for application monitoring
- **File Storage**: Local filesystem for temporary report storage and downloads