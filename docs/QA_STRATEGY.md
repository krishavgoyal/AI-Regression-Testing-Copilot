# QA Strategy

## Functional Coverage

- Link navigation and status collection
- Button and form discovery
- Authentication detection and login attempts with supplied credentials
- Redirect verification through final URL capture
- Broken image detection
- Console warning and error capture
- Failed request and slow API monitoring hooks

## Visual Regression

The worker captures full-page screenshots for each visited page. Production baseline comparison should store approved screenshots per project, viewport, browser, and commit, then compare future runs using pixel or perceptual diffs.

## AI Analysis

The AI layer is intentionally advisory. Raw evidence from Playwright is persisted first, then the LLM enriches severity, reproduction steps, expected behavior, actual behavior, and recommendations.
