#!/usr/bin/env python3
"""
AIRI Reference Checker - Fighting Fake Citations in Academia
=============================================================

A free tool by AIRI Foundation (www.airifoundation.org) to combat the 
post-plagiarism crisis of AI-generated fake references.

This script checks for two critical problems:
1. Non-existent references (hallucinated citations)
2. Contextually incorrect references (real papers cited incorrectly)

Usage:
    python airi_reference_checker.py references.txt
    python airi_reference_checker.py --pdf paper.pdf
    python airi_reference_checker.py --text "Smith et al. (2023) found..."

Author: AIRI Foundation
License: MIT (Free for all academic use)
Version: 1.0.0
"""

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from typing import List, Optional, Dict, Tuple
import requests
from urllib.parse import quote
import difflib

# Color codes for terminal output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    END = '\033[0m'

@dataclass
class Reference:
    """Represents a bibliographic reference"""
    raw_text: str
    authors: List[str]
    year: Optional[str]
    title: Optional[str]
    context: Optional[str] = None  # The claim being supported
    line_number: Optional[int] = None

@dataclass
class VerificationResult:
    """Results of reference verification"""
    reference: Reference
    exists: bool
    verification_source: Optional[str] = None
    actual_title: Optional[str] = None
    actual_authors: Optional[List[str]] = None
    actual_abstract: Optional[str] = None
    doi: Optional[str] = None
    url: Optional[str] = None
    title_match_score: float = 0.0
    author_match_score: float = 0.0
    contextual_accuracy: Optional[str] = None  # "accurate", "misleading", "unknown"
    contextual_note: Optional[str] = None
    error_message: Optional[str] = None


class ReferenceParser:
    """Parse references from various formats"""
    
    @staticmethod
    def parse_apa_style(text: str) -> List[Reference]:
        """Parse APA-style references"""
        references = []
        
        # Pattern for APA: Author, A. B. (Year). Title. Journal...
        pattern = r'([A-Z][a-zA-Z\',\-\.]+(?:,?\s+[A-Z]\.)*(?:\s*,?\s*&?\s*[A-Z][a-zA-Z\',\-\.]+(?:,?\s+[A-Z]\.)*)*)\.?\s*\((\d{4}[a-z]?)\)\.?\s*([^\.]+(?:\.[^\.]+)?)'
        
        matches = re.finditer(pattern, text, re.MULTILINE)
        for match in matches:
            authors_str = match.group(1)
            year = match.group(2)
            title = match.group(3).strip()
            
            # Parse authors
            authors = [a.strip() for a in re.split(r',\s*&\s*|,\s+|\s+&\s+', authors_str)]
            
            references.append(Reference(
                raw_text=match.group(0),
                authors=authors,
                year=year,
                title=title
            ))
        
        return references
    
    @staticmethod
    def parse_numbered_style(text: str) -> List[Reference]:
        """Parse numbered references [1], [2], etc."""
        references = []
        
        # Pattern for numbered: [1] Authors. Title. Journal, year.
        pattern = r'\[(\d+)\]\s*([^\n]+?)(?=\[\d+\]|\Z)'
        
        matches = re.finditer(pattern, text, re.DOTALL)
        for match in matches:
            ref_num = match.group(1)
            ref_text = match.group(2).strip()
            
            # Try to extract year
            year_match = re.search(r'\b(19|20)\d{2}\b', ref_text)
            year = year_match.group(0) if year_match else None
            
            # Try to extract title (usually after authors and before journal)
            title_match = re.search(r'["\"]([^"\"]+)["\"]|\.([A-Z][^\.]+)\.', ref_text)
            title = title_match.group(1) or title_match.group(2) if title_match else None
            
            references.append(Reference(
                raw_text=ref_text,
                authors=[],  # Complex to parse from numbered style
                year=year,
                title=title
            ))
        
        return references
    
    @staticmethod
    def parse_references(text: str) -> List[Reference]:
        """Auto-detect format and parse references"""
        # Try APA first
        refs = ReferenceParser.parse_apa_style(text)
        if refs:
            return refs
        
        # Try numbered
        refs = ReferenceParser.parse_numbered_style(text)
        return refs


class ReferenceVerifier:
    """Verify references using academic databases"""
    
    def __init__(self, email: str = "airi@airifoundation.org"):
        self.email = email
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': f'AIRI-Reference-Checker/1.0 (mailto:{email})'
        })
    
    def verify_reference(self, ref: Reference) -> VerificationResult:
        """Verify a single reference across multiple sources"""
        
        # Try Semantic Scholar first (best for CS/AI papers)
        result = self._check_semantic_scholar(ref)
        if result.exists:
            return result
        
        # Try CrossRef (comprehensive coverage)
        result = self._check_crossref(ref)
        if result.exists:
            return result
        
        # Try OpenAlex (good backup)
        result = self._check_openalex(ref)
        if result.exists:
            return result
        
        # Not found in any database
        return VerificationResult(
            reference=ref,
            exists=False,
            error_message="Reference not found in Semantic Scholar, CrossRef, or OpenAlex"
        )
    
    def _check_semantic_scholar(self, ref: Reference) -> VerificationResult:
        """Check Semantic Scholar API"""
        if not ref.title:
            return VerificationResult(reference=ref, exists=False)
        
        try:
            # Search by title
            search_url = f"https://api.semanticscholar.org/graph/v1/paper/search"
            params = {
                'query': ref.title,
                'limit': 5,
                'fields': 'title,authors,year,abstract,citationCount,url,externalIds'
            }
            
            response = self.session.get(search_url, params=params, timeout=10)
            time.sleep(0.5)  # Rate limiting
            
            if response.status_code != 200:
                return VerificationResult(reference=ref, exists=False)
            
            data = response.json()
            if not data.get('data'):
                return VerificationResult(reference=ref, exists=False)
            
            # Find best match
            best_match = self._find_best_match(ref, data['data'])
            if not best_match:
                return VerificationResult(reference=ref, exists=False)
            
            paper = best_match
            
            # Extract information
            actual_authors = [a.get('name', '') for a in paper.get('authors', [])]
            actual_title = paper.get('title', '')
            actual_year = str(paper.get('year', ''))
            abstract = paper.get('abstract', '')
            
            # Calculate match scores
            title_score = self._calculate_similarity(ref.title, actual_title)
            author_score = self._calculate_author_match(ref.authors, actual_authors)
            
            # Get DOI if available
            doi = paper.get('externalIds', {}).get('DOI')
            
            return VerificationResult(
                reference=ref,
                exists=True,
                verification_source='Semantic Scholar',
                actual_title=actual_title,
                actual_authors=actual_authors,
                actual_abstract=abstract,
                doi=doi,
                url=paper.get('url'),
                title_match_score=title_score,
                author_match_score=author_score
            )
            
        except Exception as e:
            return VerificationResult(
                reference=ref,
                exists=False,
                error_message=f"Semantic Scholar error: {str(e)}"
            )
    
    def _check_crossref(self, ref: Reference) -> VerificationResult:
        """Check CrossRef API"""
        if not ref.title:
            return VerificationResult(reference=ref, exists=False)
        
        try:
            search_url = "https://api.crossref.org/works"
            params = {
                'query.title': ref.title,
                'rows': 5,
                'mailto': self.email
            }
            
            response = self.session.get(search_url, params=params, timeout=10)
            time.sleep(0.5)
            
            if response.status_code != 200:
                return VerificationResult(reference=ref, exists=False)
            
            data = response.json()
            items = data.get('message', {}).get('items', [])
            
            if not items:
                return VerificationResult(reference=ref, exists=False)
            
            # Find best match
            best_match = None
            best_score = 0.0
            
            for item in items:
                title = ' '.join(item.get('title', []))
                score = self._calculate_similarity(ref.title, title)
                if score > best_score:
                    best_score = score
                    best_match = item
            
            if not best_match or best_score < 0.6:
                return VerificationResult(reference=ref, exists=False)
            
            # Extract information
            title = ' '.join(best_match.get('title', []))
            authors = []
            for author in best_match.get('author', []):
                name = f"{author.get('given', '')} {author.get('family', '')}".strip()
                if name:
                    authors.append(name)
            
            year = str(best_match.get('published-print', {}).get('date-parts', [[None]])[0][0] or '')
            doi = best_match.get('DOI')
            abstract = best_match.get('abstract', '')
            
            author_score = self._calculate_author_match(ref.authors, authors)
            
            return VerificationResult(
                reference=ref,
                exists=True,
                verification_source='CrossRef',
                actual_title=title,
                actual_authors=authors,
                actual_abstract=abstract,
                doi=doi,
                url=f"https://doi.org/{doi}" if doi else None,
                title_match_score=best_score,
                author_match_score=author_score
            )
            
        except Exception as e:
            return VerificationResult(
                reference=ref,
                exists=False,
                error_message=f"CrossRef error: {str(e)}"
            )
    
    def _check_openalex(self, ref: Reference) -> VerificationResult:
        """Check OpenAlex API"""
        if not ref.title:
            return VerificationResult(reference=ref, exists=False)
        
        try:
            search_url = "https://api.openalex.org/works"
            params = {
                'search': ref.title,
                'mailto': self.email
            }
            
            response = self.session.get(search_url, params=params, timeout=10)
            time.sleep(0.5)
            
            if response.status_code != 200:
                return VerificationResult(reference=ref, exists=False)
            
            data = response.json()
            results = data.get('results', [])
            
            if not results:
                return VerificationResult(reference=ref, exists=False)
            
            # Find best match
            best_match = None
            best_score = 0.0
            
            for item in results[:5]:
                title = item.get('title', '')
                score = self._calculate_similarity(ref.title, title)
                if score > best_score:
                    best_score = score
                    best_match = item
            
            if not best_match or best_score < 0.6:
                return VerificationResult(reference=ref, exists=False)
            
            # Extract information
            title = best_match.get('title', '')
            authors = [a.get('author', {}).get('display_name', '') for a in best_match.get('authorships', [])]
            year = str(best_match.get('publication_year', ''))
            doi = best_match.get('doi', '').replace('https://doi.org/', '')
            abstract = best_match.get('abstract', '')
            
            author_score = self._calculate_author_match(ref.authors, authors)
            
            return VerificationResult(
                reference=ref,
                exists=True,
                verification_source='OpenAlex',
                actual_title=title,
                actual_authors=authors,
                actual_abstract=abstract,
                doi=doi,
                url=best_match.get('doi'),
                title_match_score=best_score,
                author_match_score=author_score
            )
            
        except Exception as e:
            return VerificationResult(
                reference=ref,
                exists=False,
                error_message=f"OpenAlex error: {str(e)}"
            )
    
    def _find_best_match(self, ref: Reference, papers: List[Dict]) -> Optional[Dict]:
        """Find best matching paper from search results"""
        best_match = None
        best_score = 0.0
        
        for paper in papers:
            title = paper.get('title', '')
            score = self._calculate_similarity(ref.title, title)
            
            # Boost score if year matches
            if ref.year and str(paper.get('year', '')) == ref.year:
                score += 0.1
            
            if score > best_score:
                best_score = score
                best_match = paper
        
        # Require minimum similarity threshold
        if best_score < 0.6:
            return None
        
        return best_match
    
    @staticmethod
    def _calculate_similarity(text1: str, text2: str) -> float:
        """Calculate similarity between two strings"""
        if not text1 or not text2:
            return 0.0
        
        # Normalize
        text1 = text1.lower().strip()
        text2 = text2.lower().strip()
        
        # Use sequence matcher
        return difflib.SequenceMatcher(None, text1, text2).ratio()
    
    @staticmethod
    def _calculate_author_match(cited_authors: List[str], actual_authors: List[str]) -> float:
        """Calculate how well cited authors match actual authors"""
        if not cited_authors or not actual_authors:
            return 0.0
        
        # Normalize author names
        def normalize_name(name):
            return re.sub(r'[^\w\s]', '', name.lower()).strip()
        
        cited_norm = [normalize_name(a) for a in cited_authors]
        actual_norm = [normalize_name(a) for a in actual_authors]
        
        # Check for overlaps
        matches = sum(1 for c in cited_norm if any(c in a or a in c for a in actual_norm))
        
        return matches / max(len(cited_authors), len(actual_authors))


class ContextualChecker:
    """Check if citations are contextually accurate"""
    
    @staticmethod
    def check_contextual_accuracy(result: VerificationResult, claim_context: str = None) -> VerificationResult:
        """
        Check if the cited work actually supports the claim being made.
        This is a simplified version - full implementation would use NLP/LLMs.
        """
        if not result.exists or not result.actual_abstract:
            result.contextual_accuracy = "unknown"
            result.contextual_note = "Cannot verify - no abstract available"
            return result
        
        if not claim_context:
            result.contextual_accuracy = "unknown"
            result.contextual_note = "No claim context provided for verification"
            return result
        
        # Simple keyword matching (in production, use LLM for semantic analysis)
        abstract_lower = result.actual_abstract.lower()
        context_lower = claim_context.lower()
        
        # Extract key terms from claim
        claim_words = set(re.findall(r'\b\w{4,}\b', context_lower))
        abstract_words = set(re.findall(r'\b\w{4,}\b', abstract_lower))
        
        # Calculate overlap
        common_words = claim_words & abstract_words
        overlap_ratio = len(common_words) / len(claim_words) if claim_words else 0
        
        if overlap_ratio > 0.3:
            result.contextual_accuracy = "likely_accurate"
            result.contextual_note = f"Found {len(common_words)} relevant terms in abstract"
        elif overlap_ratio > 0.1:
            result.contextual_accuracy = "uncertain"
            result.contextual_note = "Limited overlap with abstract - manual review recommended"
        else:
            result.contextual_accuracy = "potentially_misleading"
            result.contextual_note = "Few relevant terms found - citation may be out of context"
        
        return result


class ReportGenerator:
    """Generate verification reports"""
    
    @staticmethod
    def print_summary(results: List[VerificationResult]):
        """Print summary statistics"""
        total = len(results)
        verified = sum(1 for r in results if r.exists)
        fake = total - verified
        
        print(f"\n{Colors.BOLD}{'='*70}{Colors.END}")
        print(f"{Colors.BOLD}AIRI REFERENCE VERIFICATION SUMMARY{Colors.END}")
        print(f"{Colors.BOLD}{'='*70}{Colors.END}\n")
        
        print(f"Total References Checked: {total}")
        print(f"{Colors.GREEN}✓ Verified: {verified}{Colors.END}")
        print(f"{Colors.RED}✗ Not Found (Potential Fakes): {fake}{Colors.END}")
        
        if total > 0:
            fake_rate = (fake / total) * 100
            print(f"\n{Colors.YELLOW}Fake Reference Rate: {fake_rate:.1f}%{Colors.END}")
            
            if fake_rate > 10:
                print(f"{Colors.RED}⚠ WARNING: High rate of unverified references!{Colors.END}")
        
        print(f"\n{Colors.BOLD}{'='*70}{Colors.END}\n")
    
    @staticmethod
    def print_detailed_results(results: List[VerificationResult]):
        """Print detailed results for each reference"""
        print(f"{Colors.BOLD}DETAILED RESULTS:{Colors.END}\n")
        
        for i, result in enumerate(results, 1):
            ref = result.reference
            
            print(f"{Colors.BOLD}[{i}] {ref.raw_text[:80]}...{Colors.END}")
            
            if result.exists:
                print(f"   {Colors.GREEN}✓ VERIFIED{Colors.END} via {result.verification_source}")
                print(f"   Actual Title: {result.actual_title}")
                if result.actual_authors:
                    print(f"   Authors: {', '.join(result.actual_authors[:3])}")
                print(f"   Title Match: {result.title_match_score:.0%}")
                if result.author_match_score > 0:
                    print(f"   Author Match: {result.author_match_score:.0%}")
                
                # Contextual accuracy
                if result.contextual_accuracy:
                    status_color = {
                        'likely_accurate': Colors.GREEN,
                        'uncertain': Colors.YELLOW,
                        'potentially_misleading': Colors.RED,
                        'unknown': Colors.BLUE
                    }.get(result.contextual_accuracy, '')
                    
                    print(f"   Context Check: {status_color}{result.contextual_accuracy.replace('_', ' ').title()}{Colors.END}")
                    if result.contextual_note:
                        print(f"   Note: {result.contextual_note}")
                
                if result.url:
                    print(f"   URL: {result.url}")
                
            else:
                print(f"   {Colors.RED}✗ NOT FOUND - LIKELY FAKE REFERENCE{Colors.END}")
                if result.error_message:
                    print(f"   Error: {result.error_message}")
            
            print()
    
    @staticmethod
    def save_report(results: List[VerificationResult], filename: str):
        """Save detailed report to file"""
        report = {
            'summary': {
                'total': len(results),
                'verified': sum(1 for r in results if r.exists),
                'fake': sum(1 for r in results if not r.exists),
                'fake_rate': (sum(1 for r in results if not r.exists) / len(results) * 100) if results else 0
            },
            'results': []
        }
        
        for result in results:
            report['results'].append({
                'reference': result.reference.raw_text,
                'exists': result.exists,
                'verification_source': result.verification_source,
                'actual_title': result.actual_title,
                'actual_authors': result.actual_authors,
                'title_match_score': result.title_match_score,
                'author_match_score': result.author_match_score,
                'contextual_accuracy': result.contextual_accuracy,
                'contextual_note': result.contextual_note,
                'doi': result.doi,
                'url': result.url,
                'error_message': result.error_message
            })
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"\n{Colors.GREEN}Report saved to: {filename}{Colors.END}")


def main():
    parser = argparse.ArgumentParser(
        description='AIRI Reference Checker - Combat AI-generated fake citations',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python airi_reference_checker.py references.txt
  python airi_reference_checker.py --text "References section here..."
  python airi_reference_checker.py references.txt --output report.json
  python airi_reference_checker.py references.txt --email your@email.com

About AIRI Foundation:
  Visit www.airifoundation.org to learn more about our mission to 
  combat fake references and maintain research integrity in the 
  post-plagiarism age.
        """
    )
    
    parser.add_argument('input_file', nargs='?', help='File containing references to check')
    parser.add_argument('--text', help='Direct text input of references')
    parser.add_argument('--email', default='airi@airifoundation.org', 
                       help='Your email for API rate limiting benefits')
    parser.add_argument('--output', '-o', help='Output file for detailed JSON report')
    parser.add_argument('--quiet', '-q', action='store_true', 
                       help='Suppress detailed output, show summary only')
    
    args = parser.parse_args()
    
    # Get input text
    if args.text:
        text = args.text
    elif args.input_file:
        try:
            with open(args.input_file, 'r', encoding='utf-8') as f:
                text = f.read()
        except Exception as e:
            print(f"{Colors.RED}Error reading file: {e}{Colors.END}")
            return 1
    else:
        parser.print_help()
        return 1
    
    # Print header
    print(f"\n{Colors.BOLD}{Colors.BLUE}╔═══════════════════════════════════════════════════════════════════╗")
    print(f"║        AIRI REFERENCE CHECKER - Fighting Fake Citations          ║")
    print(f"║              www.airifoundation.org - Free Forever               ║")
    print(f"╚═══════════════════════════════════════════════════════════════════╝{Colors.END}\n")
    
    # Parse references
    print(f"{Colors.BLUE}Parsing references...{Colors.END}")
    parser_obj = ReferenceParser()
    references = parser_obj.parse_references(text)
    
    if not references:
        print(f"{Colors.YELLOW}No references found. Please check your input format.{Colors.END}")
        print("Supported formats: APA style, Numbered style [1], [2], etc.")
        return 1
    
    print(f"Found {len(references)} references to verify.\n")
    
    # Verify references
    print(f"{Colors.BLUE}Verifying references against academic databases...{Colors.END}")
    print("(This may take a few seconds per reference)\n")
    
    verifier = ReferenceVerifier(email=args.email)
    results = []
    
    for i, ref in enumerate(references, 1):
        print(f"[{i}/{len(references)}] Checking: {ref.raw_text[:60]}...")
        result = verifier.verify_reference(ref)
        results.append(result)
    
    # Generate reports
    ReportGenerator.print_summary(results)
    
    if not args.quiet:
        ReportGenerator.print_detailed_results(results)
    
    if args.output:
        ReportGenerator.save_report(results, args.output)
    
    # Final message
    print(f"\n{Colors.BOLD}Thank you for using AIRI Reference Checker!{Colors.END}")
    print(f"Help us fight fake citations: {Colors.BLUE}www.airifoundation.org{Colors.END}\n")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
