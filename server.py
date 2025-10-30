#!/usr/bin/env python3
"""
Grants.gov API MCP Server

This MCP server provides access to the Grants.gov API for searching and retrieving
information about federal grant opportunities.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Optional
from collections import defaultdict
import requests
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("grants-gov-mcp")

# Grants.gov API configuration
GRANTS_API_BASE_URL = "https://api.grants.gov/v1/api"
GRANTS_API_TIMEOUT = 30

app = Server("grants-gov-server")


def make_grants_api_request(endpoint: str, data: dict = None) -> dict:
    """Make a request to the Grants.gov API."""
    url = f"{GRANTS_API_BASE_URL}/{endpoint}"

    try:
        response = requests.post(
            url,
            json=data,
            headers={"Content-Type": "application/json"},
            timeout=GRANTS_API_TIMEOUT
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"API request failed: {e}")
        raise Exception(f"Grants.gov API error: {str(e)}")


@app.list_tools()
async def list_tools() -> list[Tool]:
    """List available tools for the Grants.gov API."""
    return [
        Tool(
            name="search_opportunities",
            description="""Search for federal grant opportunities using various criteria.

            You can search by:
            - Keywords in title, description, or full text
            - Opportunity numbers
            - Federal agencies
            - Opportunity status (forecasted, posted, closed, archived)
            - Funding categories
            - Funding instruments (grants, cooperative agreements, etc.)
            - Eligibility criteria
            - Assistance Listing Numbers (ALN)

            Returns opportunity information including titles, agencies, deadlines, and funding details.
            No authentication required.""",
            inputSchema={
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Search keywords in opportunity titles and descriptions"
                    },
                    "oppNum": {
                        "type": "string",
                        "description": "Specific opportunity number"
                    },
                    "agencies": {
                        "type": "string",
                        "description": "Federal agency codes (e.g., 'HHS', 'DOE', 'NSF') - pipe-separated for multiple: 'HHS|DOE'"
                    },
                    "oppStatuses": {
                        "type": "string",
                        "description": "Opportunity statuses: 'forecasted', 'posted', 'closed', 'archived' - pipe-separated for multiple: 'forecasted|posted'"
                    },
                    "fundingCategories": {
                        "type": "string",
                        "description": "Funding category codes (e.g., 'HL' for Health) - pipe-separated for multiple"
                    },
                    "fundingInstruments": {
                        "type": "string",
                        "description": "Funding instrument types (e.g., 'G' for Grant, 'CA' for Cooperative Agreement)"
                    },
                    "eligibilities": {
                        "type": "string",
                        "description": "Eligible applicant types - pipe-separated for multiple"
                    },
                    "aln": {
                        "type": "string",
                        "description": "Assistance Listing Number (formerly CFDA number)"
                    },
                    "sortBy": {
                        "type": "string",
                        "description": "Field to sort by (e.g., 'openDate', 'closeDate', 'agencyName')"
                    },
                    "rows": {
                        "type": "integer",
                        "description": "Number of results to return (default: 25, max: 1000)",
                        "default": 25
                    },
                    "startRecordNum": {
                        "type": "integer",
                        "description": "Starting record number for pagination (default: 0)",
                        "default": 0
                    }
                }
            }
        ),
        Tool(
            name="get_opportunity_details",
            description="""Get detailed information about a specific grant opportunity by its opportunity ID.

            Returns comprehensive opportunity data including:
            - Full opportunity information
            - Eligibility requirements
            - Application deadlines
            - Funding amounts
            - Contact information
            - Application instructions
            - Related documents""",
            inputSchema={
                "type": "object",
                "properties": {
                    "opportunity_id": {
                        "type": "string",
                        "description": "Grants.gov Opportunity ID"
                    }
                },
                "required": ["opportunity_id"]
            }
        ),
        Tool(
            name="search_opportunities_light",
            description="""Lightweight version of search_opportunities that returns minimal fields.

            Use this when you need to process many results or only need basic information.
            Returns only: opportunityId, opportunityNumber, opportunityTitle, agencyName,
            openDate, closeDate, estimatedFunding, oppStatus.

            Same search criteria as search_opportunities.""",
            inputSchema={
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Search keywords"
                    },
                    "oppNum": {
                        "type": "string",
                        "description": "Specific opportunity number"
                    },
                    "agencies": {
                        "type": "string",
                        "description": "Federal agency codes - pipe-separated"
                    },
                    "oppStatuses": {
                        "type": "string",
                        "description": "Opportunity statuses - pipe-separated"
                    },
                    "fundingCategories": {
                        "type": "string",
                        "description": "Funding category codes - pipe-separated"
                    },
                    "fundingInstruments": {
                        "type": "string",
                        "description": "Funding instrument types"
                    },
                    "eligibilities": {
                        "type": "string",
                        "description": "Eligible applicant types - pipe-separated"
                    },
                    "aln": {
                        "type": "string",
                        "description": "Assistance Listing Number"
                    },
                    "rows": {
                        "type": "integer",
                        "description": "Number of results to return (default: 25)",
                        "default": 25
                    },
                    "startRecordNum": {
                        "type": "integer",
                        "description": "Starting record number for pagination (default: 0)",
                        "default": 0
                    }
                }
            }
        ),
        Tool(
            name="analyze_opportunity_trends",
            description="""Analyze trends in federal grant opportunities by fetching and summarizing data server-side.

            This tool is designed for large-scale analysis that would exceed context limits if done client-side.
            It fetches opportunities matching your criteria, then aggregates and summarizes the data before returning.

            Returns:
            - Total opportunities and estimated funding
            - Distribution by federal agency
            - Distribution by funding category
            - Distribution by opportunity status
            - Common themes in opportunity titles
            - Funding timelines

            Use this when you need to understand patterns across many opportunities without loading full details.""",
            inputSchema={
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Search keywords"
                    },
                    "agencies": {
                        "type": "string",
                        "description": "Federal agency codes - pipe-separated"
                    },
                    "oppStatuses": {
                        "type": "string",
                        "description": "Opportunity statuses - pipe-separated"
                    },
                    "fundingCategories": {
                        "type": "string",
                        "description": "Funding category codes - pipe-separated"
                    },
                    "max_opportunities": {
                        "type": "integer",
                        "description": "Maximum number of opportunities to analyze (default: 500, max: 1000)",
                        "default": 500
                    }
                }
            }
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    """Handle tool calls for Grants.gov API operations."""

    try:
        if name == "search_opportunities":
            result = await search_opportunities(arguments)
        elif name == "get_opportunity_details":
            result = await get_opportunity_details(arguments)
        elif name == "search_opportunities_light":
            result = await search_opportunities_light(arguments)
        elif name == "analyze_opportunity_trends":
            result = await analyze_opportunity_trends(arguments)
        else:
            raise ValueError(f"Unknown tool: {name}")

        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    except Exception as e:
        logger.error(f"Tool execution error: {e}")
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def search_opportunities(args: dict) -> dict:
    """Search for grant opportunities based on various criteria."""
    data = {}

    # Build request data from arguments
    if args.get("keyword"):
        data["keyword"] = args["keyword"]

    if args.get("oppNum"):
        data["oppNum"] = args["oppNum"]

    if args.get("agencies"):
        data["agencies"] = args["agencies"]

    if args.get("oppStatuses"):
        data["oppStatuses"] = args["oppStatuses"]

    if args.get("fundingCategories"):
        data["fundingCategories"] = args["fundingCategories"]

    if args.get("fundingInstruments"):
        data["fundingInstruments"] = args["fundingInstruments"]

    if args.get("eligibilities"):
        data["eligibilities"] = args["eligibilities"]

    if args.get("aln"):
        data["aln"] = args["aln"]

    if args.get("sortBy"):
        data["sortBy"] = args["sortBy"]

    data["rows"] = min(args.get("rows", 25), 1000)
    data["startRecordNum"] = args.get("startRecordNum", 0)

    return make_grants_api_request("search2", data)


async def get_opportunity_details(args: dict) -> dict:
    """Get detailed information about a specific opportunity."""
    opportunity_id = args["opportunity_id"]

    # Use fetchOpportunity endpoint
    data = {"oppId": opportunity_id}
    return make_grants_api_request("fetchOpportunity", data)


async def search_opportunities_light(args: dict) -> dict:
    """Lightweight search for grant opportunities with minimal fields."""
    data = {}

    # Build request data (same as search_opportunities)
    if args.get("keyword"):
        data["keyword"] = args["keyword"]

    if args.get("oppNum"):
        data["oppNum"] = args["oppNum"]

    if args.get("agencies"):
        data["agencies"] = args["agencies"]

    if args.get("oppStatuses"):
        data["oppStatuses"] = args["oppStatuses"]

    if args.get("fundingCategories"):
        data["fundingCategories"] = args["fundingCategories"]

    if args.get("fundingInstruments"):
        data["fundingInstruments"] = args["fundingInstruments"]

    if args.get("eligibilities"):
        data["eligibilities"] = args["eligibilities"]

    if args.get("aln"):
        data["aln"] = args["aln"]

    data["rows"] = min(args.get("rows", 25), 1000)
    data["startRecordNum"] = args.get("startRecordNum", 0)

    # Get full results
    response = make_grants_api_request("search2", data)

    # Extract only essential fields from opportunities
    if "oppHits" in response:
        light_opps = []
        for opp in response.get("oppHits", []):
            light_opp = {
                "opportunityId": opp.get("opportunityId"),
                "opportunityNumber": opp.get("opportunityNumber"),
                "opportunityTitle": opp.get("opportunityTitle"),
                "agencyName": opp.get("agencyName"),
                "openDate": opp.get("openDate"),
                "closeDate": opp.get("closeDate"),
                "estimatedFunding": opp.get("estimatedFunding"),
                "oppStatus": opp.get("oppStatus")
            }
            light_opps.append(light_opp)

        response["oppHits"] = light_opps

    return response


async def analyze_opportunity_trends(args: dict) -> dict:
    """Analyze trends in grant opportunities by aggregating data server-side."""
    data = {}

    # Build search parameters
    if args.get("keyword"):
        data["keyword"] = args["keyword"]

    if args.get("agencies"):
        data["agencies"] = args["agencies"]

    if args.get("oppStatuses"):
        data["oppStatuses"] = args["oppStatuses"]

    if args.get("fundingCategories"):
        data["fundingCategories"] = args["fundingCategories"]

    # Fetch data in batches
    max_opportunities = min(args.get("max_opportunities", 500), 1000)
    batch_size = 100
    all_opportunities = []

    for offset in range(0, max_opportunities, batch_size):
        data["rows"] = min(batch_size, max_opportunities - offset)
        data["startRecordNum"] = offset

        response = make_grants_api_request("search2", data)
        opportunities = response.get("oppHits", [])

        if not opportunities:
            break

        all_opportunities.extend(opportunities)

        # Check if we've reached the end
        total_hits = response.get("totalHits", 0)
        if offset + len(opportunities) >= total_hits:
            break

    # Aggregate data
    total_opps = len(all_opportunities)

    # Estimate total funding (many opportunities may not have this field)
    total_funding = 0
    opps_with_funding = 0
    for opp in all_opportunities:
        funding = opp.get("estimatedFunding")
        if funding:
            try:
                # Remove currency symbols and commas, convert to float
                funding_str = str(funding).replace("$", "").replace(",", "")
                total_funding += float(funding_str)
                opps_with_funding += 1
            except:
                pass

    # By agency
    by_agency = defaultdict(lambda: {"count": 0, "funding": 0})
    for opp in all_opportunities:
        agency = opp.get("agencyName", "Unknown")
        by_agency[agency]["count"] += 1
        funding = opp.get("estimatedFunding")
        if funding:
            try:
                funding_str = str(funding).replace("$", "").replace(",", "")
                by_agency[agency]["funding"] += float(funding_str)
            except:
                pass

    # By status
    by_status = defaultdict(int)
    for opp in all_opportunities:
        status = opp.get("oppStatus", "Unknown")
        by_status[status] += 1

    # By funding category
    by_category = defaultdict(int)
    for opp in all_opportunities:
        categories = opp.get("fundingCategories", [])
        if isinstance(categories, list):
            for cat in categories:
                category_name = cat.get("categoryName", "Unknown") if isinstance(cat, dict) else str(cat)
                by_category[category_name] += 1

    # Top 10 agencies by count
    top_agencies = sorted(by_agency.items(), key=lambda x: x[1]["count"], reverse=True)[:10]

    # Extract common themes from titles
    title_words = defaultdict(int)
    stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
                  'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'been',
                  'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
                  'could', 'should', 'may', 'might', 'can', 'using', 'through', 'program',
                  'grant', 'opportunity', 'opportunities', 'funding', 'federal'}

    for opp in all_opportunities:
        title = opp.get("opportunityTitle", "").lower()
        words = title.split()
        for word in words:
            # Clean word
            word = ''.join(c for c in word if c.isalnum())
            if len(word) > 3 and word not in stop_words:
                title_words[word] += 1

    common_themes = sorted(title_words.items(), key=lambda x: x[1], reverse=True)[:20]

    return {
        "summary": {
            "total_opportunities": total_opps,
            "total_estimated_funding": total_funding if opps_with_funding > 0 else "Not available",
            "opportunities_with_funding_info": opps_with_funding,
            "average_funding": total_funding / opps_with_funding if opps_with_funding > 0 else 0
        },
        "by_agency": dict(sorted(by_agency.items(), key=lambda x: x[1]["count"], reverse=True)),
        "by_status": dict(sorted(by_status.items(), key=lambda x: x[1], reverse=True)),
        "by_category": dict(sorted(by_category.items(), key=lambda x: x[1], reverse=True)[:10]),
        "top_agencies": [
            {
                "name": agency,
                "opportunities": data["count"],
                "total_estimated_funding": data["funding"] if data["funding"] > 0 else "Not available"
            }
            for agency, data in top_agencies
        ],
        "common_themes": [
            {"word": word, "frequency": count}
            for word, count in common_themes
        ],
        "note": f"Analysis based on {total_opps} opportunities (requested max: {max_opportunities})"
    }


async def main():
    """Run the MCP server."""
    logger.info("Starting Grants.gov MCP Server...")
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
