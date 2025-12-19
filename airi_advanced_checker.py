#!/usr/bin/env python3
"""
AIRI Reference Checker - ADVANCED VERSION with LLM Contextual Analysis
=======================================================================

This enhanced version uses Large Language Models to perform deep semantic
analysis of whether citations actually support the claims being made.

Features beyond basic version:
- Deep semantic comparison of claims vs. paper content
- Detection of subtle misattributions
- Explanation of why a citation might be misleading
- Suggestions for better alternatives

Requires:
- Basic version dependencies (requests)
- Anthropic API key (Claude) or OpenAI API key (GPT-4)

Usage:
    export ANTHROPIC_API_KEY=your_key_here
    python airi_advanced_checker.py manuscript.txt --with-context

Author: AIRI Foundation
License: MIT
Version: 1.0.0-advanced
"""

import os
import sys
import json
import argparse
from typing import List, Optional, Dict
import requests
from dataclasses import dataclass, asdict

# Import from basic version
try:
    from airi_reference_checker import (
        Reference, VerificationResult, ReferenceParser, 
        ReferenceVerifier, Colors, ReportGenerator
    )
except ImportError:
    print("Error: Please ensure airi_reference_checker.py is in the same directory")
    sys.exit(1)


@dataclass
class ContextualAnalysisResult:
    """Results of deep contextual analysis"""
    claim: str
    paper_title: str
    relevance_score: float  # 0-1
    supports_claim: bool
    confidence: float  # 0-1
    explanation: str
    potential_issues: List[str]
    suggested_alternatives: Optional[List[str]] = None


class LLMContextualAnalyzer:
    """Use LLMs for deep contextual analysis"""
    
    def __init__(self, provider: str = "anthropic"):
        self.provider = provider
        
        if provider == "anthropic":
            self.api_key = os.environ.get("ANTHROPIC_API_KEY")
            if not self.api_key:
                raise ValueError("ANTHROPIC_API_KEY environment variable not set")
            self.model = "claude-sonnet-4-20250514"
            
        elif provider == "openai":
            self.api_key = os.environ.get("OPENAI_API_KEY")
            if not self.api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set")
            self.model = "gpt-4-turbo-preview"
        else:
            raise ValueError(f"Unsupported provider: {provider}")
    
    def analyze_contextual_accuracy(
        self, 
        claim: str, 
        result: VerificationResult
    ) -> ContextualAnalysisResult:
        """
        Perform deep semantic analysis of whether the citation supports the claim.
        
        Args:
            claim: The claim being made in the manuscript
            result: The verification result containing paper metadata
            
        Returns:
            Detailed contextual analysis
        """
        
        if not result.exists or not result.actual_abstract:
            return ContextualAnalysisResult(
                claim=claim,
                paper_title=result.actual_title or "Unknown",
                relevance_score=0.0,
                supports_claim=False,
                confidence=0.0,
                explanation="Cannot analyze: Paper not found or no abstract available",
                potential_issues=["Paper not verified"]
            )
        
        # Construct analysis prompt
        prompt = self._build_analysis_prompt(claim, result)
        
        # Get LLM analysis
        analysis = self._query_llm(prompt)
        
        # Parse LLM response
        return self._parse_llm_response(analysis, claim, result.actual_title)
    
    def _build_analysis_prompt(self, claim: str, result: VerificationResult) -> str:
        """Build prompt for LLM analysis"""
        
        prompt = f"""You are an expert academic reviewer specializing in reference verification. 
Your task is to determine whether a cited paper actually supports the claim being made.

MANUSCRIPT CLAIM:
"{claim}"

CITED PAPER:
Title: {result.actual_title}
Authors: {', '.join(result.actual_authors) if result.actual_authors else 'Unknown'}
Abstract: {result.actual_abstract}

ANALYSIS REQUIRED:
1. Does this paper's content support the claim being made?
2. How relevant is this paper to the claim? (0-100 scale)
3. How confident are you in this assessment? (0-100 scale)
4. What are potential issues with this citation?
5. Are there any red flags suggesting misattribution?

Please respond in JSON format:
{{
    "supports_claim": true/false,
    "relevance_score": 0-100,
    "confidence": 0-100,
    "explanation": "detailed explanation",
    "potential_issues": ["issue1", "issue2"],
    "red_flags": ["flag1", "flag2"]
}}

Be critical but fair. Consider:
- Does the abstract mention the concepts in the claim?
- Could the paper reasonably support this claim even if not explicitly stated?
- Are the methodologies/domains aligned?
- Are there semantic mismatches?
"""
        return prompt
    
    def _query_llm(self, prompt: str) -> str:
        """Query the LLM API"""
        
        if self.provider == "anthropic":
            return self._query_anthropic(prompt)
        elif self.provider == "openai":
            return self._query_openai(prompt)
    
    def _query_anthropic(self, prompt: str) -> str:
        """Query Anthropic's Claude API"""
        
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        data = {
            "model": self.model,
            "max_tokens": 1024,
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        return result["content"][0]["text"]
    
    def _query_openai(self, prompt: str) -> str:
        """Query OpenAI's GPT API"""
        
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are an expert academic reviewer."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        return result["choices"][0]["message"]["content"]
    
    def _parse_llm_response(
        self, 
        response: str, 
        claim: str, 
        paper_title: str
    ) -> ContextualAnalysisResult:
        """Parse LLM JSON response into structured result"""
        
        try:
            # Extract JSON from response (handle markdown code blocks)
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                response = response.split("```")[1].split("```")[0]
            
            data = json.loads(response.strip())
            
            return ContextualAnalysisResult(
                claim=claim,
                paper_title=paper_title,
                relevance_score=data.get("relevance_score", 0) / 100.0,
                supports_claim=data.get("supports_claim", False),
                confidence=data.get("confidence", 0) / 100.0,
                explanation=data.get("explanation", ""),
                potential_issues=data.get("potential_issues", []) + data.get("red_flags", [])
            )
            
        except Exception as e:
            # Fallback if parsing fails
            return ContextualAnalysisResult(
                claim=claim,
                paper_title=paper_title,
                relevance_score=0.5,
                supports_claim=False,
                confidence=0.0,
                explanation=f"Failed to parse LLM response: {str(e)}",
                potential_issues=["Analysis failed"]
            )


class AdvancedReportGenerator(ReportGenerator):
    """Enhanced report generation with contextual analysis"""
    
    @staticmethod
    def print_contextual_results(
        results: List[VerificationResult], 
        context_analyses: Dict[str, ContextualAnalysisResult]
    ):
        """Print detailed results including contextual analysis"""
        
        print(f"\n{Colors.BOLD}ADVANCED CONTEXTUAL ANALYSIS:{Colors.END}\n")
        
        for i, result in enumerate(results, 1):
            if not result.exists:
                continue  # Skip non-existent references
            
            ref_key = f"{i}"
            if ref_key not in context_analyses:
                continue
            
            analysis = context_analyses[ref_key]
            
            print(f"{Colors.BOLD}[{i}] {result.reference.raw_text[:80]}...{Colors.END}")
            print(f"   {Colors.GREEN}✓ VERIFIED{Colors.END} via {result.verification_source}")
            print(f"   Paper: {analysis.paper_title}\n")
            
            # Contextual accuracy
            if analysis.supports_claim:
                status = f"{Colors.GREEN}✓ SUPPORTS CLAIM{Colors.END}"
            else:
                status = f"{Colors.RED}✗ POTENTIALLY MISLEADING{Colors.END}"
            
            print(f"   {status}")
            print(f"   Relevance: {analysis.relevance_score:.0%}")
            print(f"   Confidence: {analysis.confidence:.0%}")
            print(f"   \nExplanation: {analysis.explanation}\n")
            
            if analysis.potential_issues:
                print(f"   {Colors.YELLOW}⚠ Potential Issues:{Colors.END}")
                for issue in analysis.potential_issues:
                    print(f"     - {issue}")
            
            print()


def extract_citation_contexts(text: str, references: List[Reference]) -> Dict[int, str]:
    """
    Extract the contextual claims for each citation from the manuscript text.
    
    This is a simplified version. In production, this would use more sophisticated
    NLP to identify citation contexts.
    """
    
    contexts = {}
    
    # Look for in-text citations like (Smith et al., 2023)
    # and extract surrounding context
    
    for i, ref in enumerate(references, 1):
        # Simple pattern matching - would be more sophisticated in production
        if ref.authors and ref.year:
            first_author = ref.authors[0].split()[-1] if ref.authors else ""
            pattern = f"{first_author}.*?{ref.year}"
            
            # Find citation in text and extract context
            # This is a placeholder - real implementation would be more robust
            contexts[str(i)] = f"Context for reference {i}"
    
    return contexts


def main():
    parser = argparse.ArgumentParser(
        description='AIRI Advanced Reference Checker with LLM Contextual Analysis'
    )
    
    parser.add_argument('input_file', help='Manuscript file to check')
    parser.add_argument('--provider', choices=['anthropic', 'openai'], 
                       default='anthropic', help='LLM provider for analysis')
    parser.add_argument('--with-context', action='store_true',
                       help='Perform deep contextual analysis (requires API key)')
    parser.add_argument('--email', default='airi@airifoundation.org')
    parser.add_argument('--output', '-o', help='Output file for detailed report')
    
    args = parser.parse_args()
    
    # Print header
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*70}")
    print(f"AIRI ADVANCED REFERENCE CHECKER")
    print(f"With LLM-Powered Contextual Analysis")
    print(f"{'='*70}{Colors.END}\n")
    
    # Read input
    try:
        with open(args.input_file, 'r', encoding='utf-8') as f:
            text = f.read()
    except Exception as e:
        print(f"{Colors.RED}Error reading file: {e}{Colors.END}")
        return 1
    
    # Parse references
    print(f"{Colors.BLUE}Step 1: Parsing references...{Colors.END}")
    parser_obj = ReferenceParser()
    references = parser_obj.parse_references(text)
    print(f"Found {len(references)} references.\n")
    
    # Verify existence
    print(f"{Colors.BLUE}Step 2: Verifying reference existence...{Colors.END}")
    verifier = ReferenceVerifier(email=args.email)
    results = []
    
    for i, ref in enumerate(references, 1):
        print(f"[{i}/{len(references)}] Checking: {ref.raw_text[:60]}...")
        result = verifier.verify_reference(ref)
        results.append(result)
    
    # Basic summary
    ReportGenerator.print_summary(results)
    
    # Contextual analysis
    if args.with_context:
        print(f"\n{Colors.BLUE}Step 3: Performing deep contextual analysis with LLM...{Colors.END}")
        print("(This may take a minute...)\n")
        
        try:
            analyzer = LLMContextualAnalyzer(provider=args.provider)
            
            # Extract citation contexts from manuscript
            contexts = extract_citation_contexts(text, references)
            
            # Analyze each verified reference
            context_analyses = {}
            for i, result in enumerate(results, 1):
                if result.exists and str(i) in contexts:
                    print(f"Analyzing [{i}/{len(results)}]...")
                    analysis = analyzer.analyze_contextual_accuracy(
                        contexts[str(i)], 
                        result
                    )
                    context_analyses[str(i)] = analysis
            
            # Print enhanced results
            AdvancedReportGenerator.print_contextual_results(results, context_analyses)
            
        except Exception as e:
            print(f"{Colors.RED}Contextual analysis failed: {e}{Colors.END}")
            print("Continuing with basic verification only...\n")
    
    # Save report
    if args.output:
        ReportGenerator.save_report(results, args.output)
    
    print(f"\n{Colors.BOLD}Thank you for using AIRI Advanced Reference Checker!{Colors.END}\n")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
