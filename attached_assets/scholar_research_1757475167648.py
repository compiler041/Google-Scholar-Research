import requests
from serpapi import GoogleSearch
import json
import os
import logging
from anthropic import Anthropic

class GoogleScholarResearcher:
    """Class to handle Google Scholar research using ScrapingDog and SerpAPI"""
    
    def __init__(self):
        # Get API keys from environment variables with fallbacks
        self.scrapingdog_api_key = os.getenv("SCRAPINGDOG_API_KEY", "68bfea23007336a073a4883c")
        self.serpapi_api_key = os.getenv("SERPAPI_API_KEY", "64b7f20d172e0b0d36450c37cab556d7663e546c6ff7956e7ee138053c3c800d")
        self.scrapingdog_url = "https://api.scrapingdog.com/google_scholar"
        
        # Initialize Anthropic client
        anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
        self.anthropic_client = Anthropic(api_key=anthropic_api_key) if anthropic_api_key else None
        
        # Set up logging
        self.logger = logging.getLogger(__name__)
    
    def _is_name_similar(self, search_name, found_name):
        """Check if the found name is similar to the searched name"""
        if not search_name or not found_name:
            return False
        
        search_name = search_name.lower().strip()
        found_name = found_name.lower().strip()
        
        # Exact match
        if search_name == found_name:
            return True
        
        # Split names into parts
        search_parts = set(search_name.split())
        found_parts = set(found_name.split())
        
        # Check if at least 2 name parts match (for common names like "John Smith")
        # or if more than 60% of name parts match
        common_parts = search_parts.intersection(found_parts)
        if len(common_parts) >= 2 or len(common_parts) / max(len(search_parts), len(found_parts)) >= 0.6:
            return True
        
        return False

    def get_author_ids(self, author_name, institute=None):
        """Get author IDs using ScrapingDog API with improved filtering"""
        # Build search query with optional institute filter
        query = f"author:{author_name}"
        if institute:
            query += f" {institute}"
        
        params = {
            "api_key": self.scrapingdog_api_key,
            "query": query,
            "language": "en",
            "page": 0,
            "results": 10
        }
        
        try:
            response = requests.get(self.scrapingdog_url, params=params, timeout=30)
            
            if response.status_code != 200:
                self.logger.error(f"ScrapingDog API error: {response.status_code}")
                raise Exception(f"ScrapingDog API returned status code {response.status_code}")
            
            data = response.json()
            author_ids = []
            
            # Priority 1: Get author IDs from profiles section (main authors)
            if "profiles" in data and "authors" in data["profiles"]:
                for author in data["profiles"]["authors"]:
                    if "author_id" in author:
                        # Verify the author name matches what we're looking for
                        if "name" in author and self._is_name_similar(author_name, author["name"]):
                            # Additional institute filtering if specified
                            if institute:
                                author_affiliation = author.get('affiliations', '').lower()
                                if institute.lower() in author_affiliation or any(word in author_affiliation for word in institute.lower().split()):
                                    author_ids.append(author["author_id"])
                                    self.logger.info(f"Found matching profile with institute: {author['name']} at {author.get('affiliations', 'Unknown')} (ID: {author['author_id']})")
                                else:
                                    self.logger.debug(f"Skipping {author['name']} - institute mismatch: {author.get('affiliations', 'Unknown')}")
                            else:
                                author_ids.append(author["author_id"])
                                self.logger.info(f"Found matching profile: {author['name']} (ID: {author['author_id']})")
                        elif "author_id" in author and "name" not in author:
                            # If no name in profile data, add it for further verification
                            author_ids.append(author["author_id"])
            
            # Priority 2: Only if no profiles found, check scholar_results with strict name matching
            if not author_ids and "scholar_results" in data:
                self.logger.info("No profiles found, checking scholar results with name matching")
                for result in data["scholar_results"]:
                    if "authors" in result:
                        for author in result["authors"]:
                            if ("author_id" in author and "name" in author and 
                                author["author_id"] not in author_ids and
                                self._is_name_similar(author_name, author["name"])):
                                # Additional institute filtering if specified
                                if institute:
                                    author_affiliation = author.get('affiliations', '').lower()
                                    if institute.lower() in author_affiliation or any(word in author_affiliation for word in institute.lower().split()):
                                        author_ids.append(author["author_id"])
                                        self.logger.info(f"Found matching author in results with institute: {author['name']} at {author.get('affiliations', 'Unknown')} (ID: {author['author_id']})")
                                    else:
                                        self.logger.debug(f"Skipping {author['name']} from results - institute mismatch: {author.get('affiliations', 'Unknown')}")
                                else:
                                    author_ids.append(author["author_id"])
                                    self.logger.info(f"Found matching author in results: {author['name']} (ID: {author['author_id']})")
            
            self.logger.info(f"Found {len(author_ids)} filtered author ID(s) for '{author_name}'")
            return author_ids
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Network error when calling ScrapingDog API: {str(e)}")
            raise Exception(f"Network error: {str(e)}")
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error from ScrapingDog API: {str(e)}")
            raise Exception("Invalid response from ScrapingDog API")
        except Exception as e:
            self.logger.error(f"Unexpected error in get_author_ids: {str(e)}")
            raise
    
    def get_author_details_and_articles(self, author_id):
        """Get author details and articles using SerpAPI"""
        params = {
            "engine": "google_scholar_author",
            "author_id": author_id,
            "api_key": self.serpapi_api_key
        }
        
        try:
            search = GoogleSearch(params)
            results = search.get_dict()
            
            # Extract author information
            author = results.get("author", {})
            
            # Extract articles
            articles = results.get("articles", [])
            
            self.logger.info(f"Retrieved data for author ID {author_id}: {author.get('name', 'Unknown')} with {len(articles)} articles")
            
            return {
                "author": author,
                "articles": articles
            }
            
        except Exception as e:
            self.logger.error(f"SerpAPI error for author ID {author_id}: {str(e)}")
            raise Exception(f"SerpAPI error: {str(e)}")
    
    def search_author(self, author_name, institute=None):
        """Main method to search for an author and return all results"""
        if not author_name or not author_name.strip():
            raise ValueError("Author name cannot be empty")
        
        author_name = author_name.strip()
        if institute:
            institute = institute.strip()
            self.logger.info(f"Starting search for author: {author_name} at institute: {institute}")
        else:
            self.logger.info(f"Starting search for author: {author_name}")
        
        # Step 1: Get author IDs
        author_ids = self.get_author_ids(author_name, institute)
        
        if not author_ids:
            self.logger.warning(f"No author IDs found for '{author_name}'")
            return []
        
        # Step 2: Get detailed information for each author
        results = []
        for author_id in author_ids:
            try:
                author_data = self.get_author_details_and_articles(author_id)
                results.append(author_data)
            except Exception as e:
                self.logger.error(f"Failed to get data for author ID {author_id}: {str(e)}")
                # Continue with other authors even if one fails
                continue
        
        # Step 3: Add AI analysis if Anthropic client is available
        if self.anthropic_client:
            try:
                for result in results:
                    ai_analysis = self.generate_ai_analysis(result)
                    result['ai_analysis'] = ai_analysis
                self.logger.info("Added AI analysis to all author results")
            except Exception as e:
                self.logger.error(f"Failed to generate AI analysis: {str(e)}")
                # Continue without AI analysis if it fails
        
        self.logger.info(f"Successfully retrieved data for {len(results)} author(s)")
        return results
    
    def generate_ai_analysis(self, author_data):
        """Generate AI-powered analysis of author's research profile"""
        if not self.anthropic_client:
            return None
        
        try:
            author = author_data.get('author', {})
            articles = author_data.get('articles', [])
            
            # Prepare data for analysis
            author_name = author.get('name', 'Unknown')
            affiliations = author.get('affiliations', 'Not specified')
            interests = [interest.get('title', '') for interest in author.get('interests', [])]
            
            # Debug: Print the entire author data structure
            self.logger.debug(f"Full author data for debugging: {json.dumps(author, indent=2)}")
            
            # Get citation stats - comprehensive extraction
            cited_by = author.get('cited_by', {})
            total_citations = 0
            h_index = 0
            i10_index = 0
            
            self.logger.debug(f"Citation data structure: {cited_by}")
            
            # Method 1: Check 'table' structure
            if 'table' in cited_by and isinstance(cited_by['table'], list):
                for stat in cited_by['table']:
                    self.logger.debug(f"Processing stat: {stat}")
                    
                    # Extract citations
                    if 'citations' in stat:
                        if isinstance(stat['citations'], dict) and 'all' in stat['citations']:
                            total_citations = int(stat['citations']['all']) if stat['citations']['all'] else 0
                        elif isinstance(stat['citations'], (int, str)):
                            total_citations = int(stat['citations']) if str(stat['citations']).isdigit() else 0
                    
                    # Extract h-index
                    if 'h_index' in stat:
                        if isinstance(stat['h_index'], dict) and 'all' in stat['h_index']:
                            h_index = int(stat['h_index']['all']) if stat['h_index']['all'] else 0
                        elif isinstance(stat['h_index'], (int, str)):
                            h_index = int(stat['h_index']) if str(stat['h_index']).isdigit() else 0
                    
                    # Extract i10-index
                    if 'i10_index' in stat:
                        if isinstance(stat['i10_index'], dict) and 'all' in stat['i10_index']:
                            i10_index = int(stat['i10_index']['all']) if stat['i10_index']['all'] else 0
                        elif isinstance(stat['i10_index'], (int, str)):
                            i10_index = int(stat['i10_index']) if str(stat['i10_index']).isdigit() else 0
            
            # Method 2: Direct values in cited_by
            elif cited_by:
                # Try direct citation values
                if 'all' in cited_by:
                    total_citations = int(cited_by['all']) if cited_by['all'] else 0
                elif 'citations' in cited_by:
                    total_citations = int(cited_by['citations']) if cited_by['citations'] else 0
                
                # Try direct h_index values
                if 'h_index' in cited_by:
                    h_index = int(cited_by['h_index']) if cited_by['h_index'] else 0
            
            # Method 3: Check for author-level citation counts
            if total_citations == 0:
                # Check author object directly for citation info
                if 'citations' in author:
                    total_citations = int(author['citations']) if author['citations'] else 0
                elif 'total_citations' in author:
                    total_citations = int(author['total_citations']) if author['total_citations'] else 0
                
            self.logger.info(f"Extracted citation stats - Citations: {total_citations}, H-Index: {h_index}, i10-Index: {i10_index}")
            
            # Get recent publications info
            recent_articles = articles[:5] if articles else []
            article_titles = [article.get('title', '') for article in recent_articles]
            
            # Create prompt for analysis
            prompt = f"""Analyze this academic researcher's profile and provide insights:

Author: {author_name}
Affiliation: {affiliations}
Research Interests: {', '.join(interests) if interests else 'Not specified'}
Total Citations: {total_citations}
H-Index: {h_index}
Recent Publications: {'; '.join(article_titles[:3]) if article_titles else 'None found'}

Please provide:
1. A brief summary of their research focus and expertise
2. Assessment of their research impact based on citation metrics
3. Key insights about their publication patterns and research contributions

Keep the analysis concise (3-4 sentences total) and professional."""

            # Make API call to Anthropic
            response = self.anthropic_client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=300,
                messages=[{"role": "user", "content": prompt}]
            )
            
            # Extract text from response
            analysis_text = "Analysis could not be generated."
            if response.content and len(response.content) > 0:
                content_block = response.content[0]
                if hasattr(content_block, 'text'):
                    analysis_text = content_block.text
                else:
                    # Try to get the content as string
                    analysis_text = str(content_block)
            
            # Parse the response into structured format
            analysis = {
                'summary': analysis_text,
                'impact_score': self._calculate_impact_score(total_citations, h_index, len(articles)),
                'citation_analysis': self._analyze_citations(articles),
                'generated_at': 'AI-generated analysis'
            }
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Error generating AI analysis: {str(e)}")
            return None
    
    def _calculate_impact_score(self, citations, h_index, publication_count):
        """Calculate a simple impact score based on metrics"""
        try:
            citations = int(citations) if citations else 0
            h_index = int(h_index) if h_index else 0
            publication_count = int(publication_count) if publication_count else 0
            
            # Simple scoring algorithm
            if citations >= 1000 and h_index >= 20:
                return "High Impact"
            elif citations >= 500 and h_index >= 10:
                return "Moderate Impact"
            elif citations >= 100 and h_index >= 5:
                return "Emerging Impact"
            else:
                return "Early Career"
        except:
            return "Unknown"
    
    def _analyze_citations(self, articles):
        """Analyze citation patterns in publications"""
        if not articles:
            return "No articles available for analysis"
        
        try:
            cited_articles = []
            total_citations = 0
            
            for article in articles:
                if 'cited_by' in article and 'value' in article['cited_by']:
                    citations = article['cited_by']['value']
                    if citations:
                        cited_articles.append(citations)
                        total_citations += citations
            
            if not cited_articles:
                return "Limited citation data available"
            
            avg_citations = total_citations / len(cited_articles)
            most_cited = max(cited_articles)
            
            return f"Average {avg_citations:.1f} citations per paper, highest cited work has {most_cited} citations"
            
        except Exception as e:
            return "Unable to analyze citation patterns"
