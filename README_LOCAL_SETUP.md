# Google Scholar Author Research Tool - Local Setup

## Files Required

Make sure you have all these files in your project directory:

### Core Application Files
- `app.py` - Main Flask application
- `main.py` - Application entry point
- `scholar_research.py` - Core research logic with AI analysis
- `local_requirements.txt` - Python dependencies

### Template Files (create `templates/` folder)
- `templates/base.html` - Base template with styling
- `templates/index.html` - Home page with search form
- `templates/results.html` - Results page with beautiful AI analysis UI

### Static Files (create `static/downloads/` folder)
- `static/downloads/` - Directory for generated reports (will be created automatically)

## Installation Commands

1. **Create and activate virtual environment:**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. **Install dependencies:**
```bash
pip install -r local_requirements.txt
```

3. **Set environment variables (optional but recommended):**
```bash
# For AI analysis (get from https://console.anthropic.com/)
export ANTHROPIC_API_KEY=your_anthropic_api_key_here

# For session security
export SESSION_SECRET=your_random_secret_key_here
```

4. **Run the application:**
```bash
python main.py
```

Or with gunicorn for production:
```bash
gunicorn --bind 0.0.0.0:5000 --reload main:app
```

## Features

✅ **Author Search** - Find academic authors from Google Scholar
✅ **AI Analysis** - Comprehensive research profile analysis with Claude AI
✅ **Citation Calculation** - Smart calculation from publications when main metrics aren't available
✅ **Beautiful UI** - Color-coded sections, metrics dashboard, and publication showcase
✅ **Report Generation** - Download detailed TXT reports
✅ **Fallback Analysis** - Works even without AI API key using calculated metrics

## API Keys (Optional)

- **ANTHROPIC_API_KEY**: For enhanced AI analysis (free tier available)
- **SCRAPINGDOG_API_KEY**: For Google Scholar search (has fallback)
- **SERPAPI_API_KEY**: For detailed author data (has fallback)

The application will work with fallback analysis even without these keys!

## Access

Once running, open your browser to:
- http://localhost:5000

Enjoy researching academic authors with beautiful AI-powered analysis! 🚀