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
        # The newest Anthropic model is "claude-sonnet-4-20250514", not "claude-3-7-sonnet-20250219", "claude-3-5-sonnet-20241022" nor "claude-3-sonnet-20240229".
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
                # Add fallback AI analysis with calculated metrics
                for result in results:
                    if 'ai_analysis' not in result:
                        result['ai_analysis'] = self.generate_fallback_analysis(result)
        else:
            self.logger.warning("Anthropic API key not available, using fallback analysis")
            # Generate fallback analysis without AI
            for result in results:
                result['ai_analysis'] = self.generate_fallback_analysis(result)
        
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
            
            # Get citation stats - comprehensive extraction with fallback calculation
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
            
            # Method 2: Check for direct fields
            elif 'citations' in cited_by:
                if isinstance(cited_by['citations'], dict) and 'all' in cited_by['citations']:
                    total_citations = int(cited_by['citations']['all']) if cited_by['citations']['all'] else 0
                elif isinstance(cited_by['citations'], (int, str)):
                    total_citations = int(cited_by['citations']) if str(cited_by['citations']).isdigit() else 0
            
            # Get recent publications for analysis
            recent_articles = articles[:5] if articles else []
            article_titles = [article.get('title', '') for article in recent_articles]
            
            # Get comprehensive publication data for analysis
            top_publications = []
            calculated_total_citations = 0
            calculated_h_index = 0
            
            for article in articles[:20]:  # Analyze top 20 publications for better metrics
                pub_info = {
                    'title': article.get('title', ''),
                    'authors': article.get('authors', ''),
                    'citations': 0,
                    'year': article.get('year', 'Unknown'),
                    'publication_info': article.get('publication_info', {})
                }
                
                # Extract citation count from publication
                if article.get('cited_by'):
                    if isinstance(article['cited_by'], dict):
                        if 'value' in article['cited_by']:
                            pub_info['citations'] = int(article['cited_by']['value']) if article['cited_by']['value'] else 0
                        elif 'citation_count' in article['cited_by']:
                            pub_info['citations'] = int(article['cited_by']['citation_count']) if article['cited_by']['citation_count'] else 0
                    elif isinstance(article['cited_by'], (int, str)):
                        pub_info['citations'] = int(article['cited_by']) if str(article['cited_by']).isdigit() else 0
                
                if isinstance(pub_info['publication_info'], dict):
                    pub_info['venue'] = pub_info['publication_info'].get('summary', '')
                else:
                    pub_info['venue'] = str(pub_info['publication_info'])
                
                top_publications.append(pub_info)
                calculated_total_citations += pub_info['citations']
            
            # Calculate H-index from publications (number of papers with at least h citations)
            citation_counts = [pub['citations'] for pub in top_publications]
            citation_counts.sort(reverse=True)
            for i, citations in enumerate(citation_counts, 1):
                if citations >= i:
                    calculated_h_index = i
                else:
                    break
            
            # Use calculated values if author metrics are missing or zero
            if total_citations == 0 and calculated_total_citations > 0:
                total_citations = calculated_total_citations
                self.logger.info(f"Using calculated total citations: {total_citations}")
            
            if h_index == 0 and calculated_h_index > 0:
                h_index = calculated_h_index
                self.logger.info(f"Using calculated H-index: {h_index}")
            
            # Calculate i10-index (publications with 10+ citations)
            if i10_index == 0:
                i10_index = len([pub for pub in top_publications if pub['citations'] >= 10])
                self.logger.info(f"Calculated i10-index: {i10_index}")
            
            # Calculate total citations from publications as backup
            total_pub_citations = calculated_total_citations
            
            # Prepare comprehensive prompt for AI analysis
            prompt = f"""
            Create a comprehensive research profile analysis for this academic author:

            AUTHOR PROFILE:
            Name: {author_name}
            Affiliation: {affiliations}
            Research Interests: {', '.join(interests) if interests else 'Not specified'}
            
            METRICS:
            Total Citations: {total_citations}
            H-Index: {h_index}
            i10-Index: {i10_index}
            Total Publications: {len(articles)}
            
            TOP PUBLICATIONS WITH CITATIONS:
            {chr(10).join([f"• {pub['title']} ({pub['citations']} citations) - {pub['venue']} ({pub['year']})" for pub in top_publications[:10]])}
            
            Please provide a detailed analysis including:
            
            1. PROFILE SUMMARY: A comprehensive overview of the author's research contributions, expertise areas, and academic standing in their field.
            
            2. RESEARCH IMPACT ASSESSMENT: Evaluate their impact level as one of these categories:
               - "Leading Authority" (top-tier researcher, >1000 citations, h-index >20)
               - "Established Expert" (well-recognized researcher, 500-1000 citations, h-index 10-20)
               - "Emerging Researcher" (promising early-career, 100-500 citations, h-index 5-10)
               - "Early Career" (new researcher, <100 citations, h-index <5)
            
            3. KEY PUBLICATIONS ANALYSIS: Identify and analyze their most impactful publications, noting citation patterns and research themes.
            
            4. CITATION PATTERN ANALYSIS: Describe their citation trajectory, research consistency, and academic influence trends.
            
            5. RESEARCH TRAJECTORY: Analyze their publication timeline and evolution of research focus.
            
            Format your response clearly with each section, focusing on specific insights about their research contributions and academic impact.
            """
            
            # The newest Anthropic model is "claude-sonnet-4-20250514"
            response = self.anthropic_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1500,  # Increased for more detailed analysis
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )
            
            ai_response = response.content[0].text if hasattr(response.content[0], 'text') else str(response.content[0])
            
            # Parse the response into structured data with enhanced parsing
            lines = ai_response.split('\n')
            summary = ""
            impact_score = "Unknown"
            citation_analysis = ""
            key_publications_analysis = ""
            research_trajectory = ""
            
            current_section = ""
            section_content = []
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Detect section headers
                if "profile summary" in line.lower() or "1." in line:
                    if current_section and section_content:
                        # Save previous section
                        if current_section == "summary":
                            summary = " ".join(section_content)
                        elif current_section == "impact":
                            impact_score = " ".join(section_content)
                        elif current_section == "publications":
                            key_publications_analysis = " ".join(section_content)
                        elif current_section == "citation":
                            citation_analysis = " ".join(section_content)
                        elif current_section == "trajectory":
                            research_trajectory = " ".join(section_content)
                    current_section = "summary"
                    section_content = []
                elif "research impact assessment" in line.lower() or "impact level" in line.lower() or "2." in line:
                    if current_section and section_content:
                        if current_section == "summary":
                            summary = " ".join(section_content)
                    current_section = "impact"
                    section_content = []
                elif "key publications analysis" in line.lower() or "3." in line:
                    if current_section and section_content:
                        if current_section == "impact":
                            # Extract impact level from content
                            content_text = " ".join(section_content)
                            for level in ["Leading Authority", "Established Expert", "Emerging Researcher", "Early Career"]:
                                if level.lower() in content_text.lower():
                                    impact_score = level
                                    break
                            if impact_score == "Unknown":
                                impact_score = content_text[:100] + "..." if len(content_text) > 100 else content_text
                    current_section = "publications"
                    section_content = []
                elif "citation pattern analysis" in line.lower() or "4." in line:
                    if current_section and section_content:
                        if current_section == "publications":
                            key_publications_analysis = " ".join(section_content)
                    current_section = "citation"
                    section_content = []
                elif "research trajectory" in line.lower() or "5." in line:
                    if current_section and section_content:
                        if current_section == "citation":
                            citation_analysis = " ".join(section_content)
                    current_section = "trajectory"
                    section_content = []
                elif current_section and line and not line.startswith("-") and not line.startswith("•"):
                    # Add content to current section
                    section_content.append(line)
            
            # Save the last section
            if current_section and section_content:
                if current_section == "summary":
                    summary = " ".join(section_content)
                elif current_section == "impact":
                    content_text = " ".join(section_content)
                    for level in ["Leading Authority", "Established Expert", "Emerging Researcher", "Early Career"]:
                        if level.lower() in content_text.lower():
                            impact_score = level
                            break
                    if impact_score == "Unknown":
                        impact_score = content_text[:100] + "..." if len(content_text) > 100 else content_text
                elif current_section == "publications":
                    key_publications_analysis = " ".join(section_content)
                elif current_section == "citation":
                    citation_analysis = " ".join(section_content)
                elif current_section == "trajectory":
                    research_trajectory = " ".join(section_content)
            
            # Fallback parsing if structured parsing fails
            if not summary:
                # Try to extract first substantial paragraph as summary
                paragraphs = [p.strip() for p in ai_response.split('\n\n') if p.strip() and len(p.strip()) > 50]
                summary = paragraphs[0] if paragraphs else "Comprehensive AI analysis generated successfully"
            
            self.logger.info(f"Generated AI analysis for {author_name}")
            
            return {
                'summary': summary,
                'impact_score': impact_score,
                'citation_analysis': citation_analysis,
                'key_publications_analysis': key_publications_analysis,
                'research_trajectory': research_trajectory,
                'total_citations': total_citations,
                'h_index': h_index,
                'i10_index': i10_index,
                'top_publications': top_publications,
                'full_ai_response': ai_response  # Include full response for detailed reports
            }
            
        except Exception as e:
            self.logger.error(f"AI analysis error: {str(e)}")
            return {
                'summary': 'AI analysis temporarily unavailable',
                'impact_score': 'Unknown',
                'citation_analysis': 'Analysis could not be completed',
                'error': str(e)
            }
    
    def generate_fallback_analysis(self, author_data):
        """Generate analysis using calculated metrics when AI is not available"""
        try:
            author = author_data.get('author', {})
            articles = author_data.get('articles', [])
            
            author_name = author.get('name', 'Unknown')
            affiliations = author.get('affiliations', 'Not specified')
            interests = [interest.get('title', '') for interest in author.get('interests', [])]
            
            # Calculate metrics from publications
            total_citations = 0
            h_index = 0
            i10_index = 0
            top_publications = []
            
            for article in articles[:20]:
                pub_info = {
                    'title': article.get('title', ''),
                    'authors': article.get('authors', ''),
                    'citations': 0,
                    'year': article.get('year', 'Unknown'),
                    'publication_info': article.get('publication_info', {})
                }
                
                # Extract citation count
                if article.get('cited_by'):
                    if isinstance(article['cited_by'], dict):
                        if 'value' in article['cited_by']:
                            pub_info['citations'] = int(article['cited_by']['value']) if article['cited_by']['value'] else 0
                    elif isinstance(article['cited_by'], (int, str)):
                        pub_info['citations'] = int(article['cited_by']) if str(article['cited_by']).isdigit() else 0
                
                if isinstance(pub_info['publication_info'], dict):
                    pub_info['venue'] = pub_info['publication_info'].get('summary', '')
                else:
                    pub_info['venue'] = str(pub_info['publication_info'])
                
                top_publications.append(pub_info)
                total_citations += pub_info['citations']
            
            # Calculate H-index
            citation_counts = [pub['citations'] for pub in top_publications]
            citation_counts.sort(reverse=True)
            for i, citations in enumerate(citation_counts, 1):
                if citations >= i:
                    h_index = i
                else:
                    break
            
            # Calculate i10-index
            i10_index = len([pub for pub in top_publications if pub['citations'] >= 10])
            
            # Determine impact level based on metrics
            if total_citations > 1000 and h_index > 20:
                impact_score = "Leading Authority"
            elif total_citations > 500 and h_index > 10:
                impact_score = "Established Expert"
            elif total_citations > 100 and h_index > 5:
                impact_score = "Emerging Researcher"
            else:
                impact_score = "Early Career"
            
            # Generate summary based on metrics
            summary = f"Academic researcher with {total_citations} total citations and an H-index of {h_index}. "
            if interests:
                summary += f"Research focuses on {', '.join(interests[:3])}. "
            summary += f"Has published {len(articles)} papers with {i10_index} having 10+ citations."
            
            # Basic citation analysis
            if top_publications:
                most_cited = max(top_publications, key=lambda x: x['citations'])
                citation_analysis = f"Most cited work: '{most_cited['title'][:50]}...' with {most_cited['citations']} citations. "
                avg_citations = total_citations / len(top_publications) if top_publications else 0
                citation_analysis += f"Average citations per paper: {avg_citations:.1f}."
            else:
                citation_analysis = "Citation analysis not available due to limited publication data."
            
            # Research trajectory analysis
            years = [pub.get('year', '') for pub in top_publications if pub.get('year', '').isdigit()]
            if years:
                years = [int(y) for y in years]
                career_span = max(years) - min(years) if len(set(years)) > 1 else 0
                research_trajectory = f"Academic career spanning {career_span} years ({min(years)}-{max(years)}). "
                recent_pubs = len([y for y in years if y >= max(years) - 2])
                research_trajectory += f"Recent productivity: {recent_pubs} publications in last 2 years."
            else:
                research_trajectory = "Career timeline analysis not available."
            
            # Key publications analysis
            top_cited = sorted(top_publications, key=lambda x: x['citations'], reverse=True)[:5]
            if top_cited:
                key_publications_analysis = f"Top publications include: {top_cited[0]['title'][:50]}... ({top_cited[0]['citations']} citations)"
                if len(top_cited) > 1:
                    key_publications_analysis += f" and {top_cited[1]['title'][:50]}... ({top_cited[1]['citations']} citations)."
            else:
                key_publications_analysis = "Key publications analysis not available."
            
            return {
                'summary': summary,
                'impact_score': impact_score,
                'citation_analysis': citation_analysis,
                'key_publications_analysis': key_publications_analysis,
                'research_trajectory': research_trajectory,
                'total_citations': total_citations,
                'h_index': h_index,
                'i10_index': i10_index,
                'top_publications': top_publications,
                'full_ai_response': 'Generated using calculated metrics (AI analysis not available)'
            }
            
        except Exception as e:
            self.logger.error(f"Fallback analysis error: {str(e)}")
            return {
                'summary': 'Research profile analysis based on available publication data',
                'impact_score': 'Calculated',
                'citation_analysis': 'Basic metric-based analysis',
                'key_publications_analysis': 'Publication analysis not available',
                'research_trajectory': 'Timeline analysis not available',
                'total_citations': 0,
                'h_index': 0,
                'i10_index': 0,
                'top_publications': [],
                'full_ai_response': 'Fallback analysis due to processing error'
            }
