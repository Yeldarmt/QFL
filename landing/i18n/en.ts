/**
 * Английский словарь. Форму задаёт казахский (`Messages`): пропущенный ключ роняет `vue-tsc`.
 */

import type { Messages } from './kk'

export const en: Messages = {
  site: {
    name: 'QFL Fantasy',
    description:
      'QFL Fantasy is fantasy football for the Kazakhstan Premier League: pick a squad, score '
      + 'from real match reports, and compete with friends in a mini-league.',
  },

  nav: {
    home: 'Home',
    rules: 'Game rules',
    privacy: 'Privacy policy',
    sections: 'Sections',
    languageLabel: 'Language',
    skipToContent: 'Skip to content',
  },

  home: {
    metaTitle: 'QFL Fantasy — fantasy football for the Kazakhstan Premier League',
    heroTitle: 'Pick your squad and score through the KPL rounds',
    heroLead:
      'Points come from real match reports, and every point stands on a specific event: a goal, '
      + 'an assist, a clean sheet, a card.',
    heroNote: 'The app is being prepared for release in the stores.',

    featuresTitle: 'What the app does',
    features: {
      squad: {
        title: 'Squad',
        body:
          '15 players, a budget of 100.0m in game currency, and no more than three players from '
          + 'one club. The '
          + 'starting eleven needs one goalkeeper, at least three defenders and at least one '
          + 'forward.',
      },
      points: {
        title: 'Points you can audit',
        body:
          'Every line of a round score points at a specific match event. When the report '
          + 'changes, the score is recalculated and you can see which line moved.',
      },
      leagues: {
        title: 'Mini-leagues',
        body:
          'Create a private league with friends and send the invite as a link. The league '
          + 'table updates after every round.',
      },
      pushes: {
        title: 'Notifications',
        body:
          'Deadline, points, a goal by your club, kick-off and full time, announced line-ups — '
          + 'six categories, each switched off on its own. Quiet hours included.',
      },
      reference: {
        title: 'No account needed',
        body:
          'Matches, the league table, clubs and players are open without an account. An account '
          + 'is only needed for fantasy.',
      },
      languages: {
        title: 'Three languages',
        body:
          'The app speaks Kazakh; Russian and English are there too. Notifications arrive in '
          + 'the language you picked.',
      },
    },

    screensTitle: 'What the app looks like',
    screensNote: 'Screens captured on test data.',
    screens: {
      squad: 'My team screen: the squad on the pitch, the budget and the time to the deadline',
      points: 'Round score breakdown: every line points at a match event',
      matches: 'Match feed: dates and scores by round',
      standings: 'League table: games played, goal difference and points',
    },

    rulesTeaserTitle: 'How points are scored',
    rulesTeaserBody:
      'Goals, assists, clean sheets, cards — the full table is on the rules page.',
    rulesTeaserAction: 'Read the rules',
  },

  rules: {
    metaTitle: 'Game rules — QFL Fantasy',
    metaDescription:
      'QFL Fantasy rules: squad, budget, transfers, deadline, captain and the scoring table.',
    title: 'Game rules',
    lead: 'QFL Fantasy adapts the fantasy football format to the Kazakhstan Premier League.',
    liveNote:
      'The numbers below are the starting set for the series. An administrator can change them '
      + 'without a new release, so the set actually in force is always shown in the app.',

    squadTitle: 'Squad',
    squad: {
      composition: 'A squad has 15 players: 2 goalkeepers, 5 defenders, 5 midfielders, 3 forwards.',
      budget: 'The budget is 100.0m in game currency. Player prices at the start of a series are '
        + 'set by an administrator.',
      clubLimit: 'No more than three players from any one club.',
      starting:
        'The starting eleven is 11 of the 15. Any formation works, as long as there is one '
        + 'goalkeeper, at least three defenders and at least one forward.',
      captain:
        'The captain scores double. If the captain does not appear, the doubling goes to the '
        + 'vice-captain; if neither appears, there is no doubling in that round.',
      transfers:
        'One free transfer per round. An unused one carries over, but no more than two are ever '
        + 'banked; each transfer beyond the limit costs 4 points.',
      autoSubs:
        'Automatic substitutions run once the round is complete: a starter who never appeared is '
        + 'replaced by the first eligible player on your bench, in the order you set. Only a '
        + 'goalkeeper can replace a goalkeeper, and if nobody on the bench fits, no substitution '
        + 'is made.',
    },

    deadlineTitle: 'Deadline and rounds',
    deadline: {
      lock:
        'The deadline is one hour before the first match of the round. After it the squad is '
        + 'frozen: no transfer, no change in the starting eleven, no new captain.',
      moves:
        'If the league moves a match, a deadline that has not passed yet moves with it. The '
        + 'deadline is always visible on the team screen.',
      inherited:
        'If you do not pick a squad for a new round, the previous squad carries over at the '
        + 'deadline — captain, vice-captain and bench order included. A missed round does not '
        + 'leave you without points.',
      order:
        'Rounds of a series follow deadlines, not numbers: the league can move whole rounds, and '
        + 'the order in the app is the order you actually play.',
    },

    chipsTitle: 'Chips',
    chipsLead:
      'Each chip is played once per series, and no two chips can be used in the same round. '
      + 'You pick a chip in the app, before the deadline.',
    chips: {
      tripleCaptain: 'Triple captain — the captain scores triple instead of double.',
      benchBoost: 'Bench boost — all fifteen players score in this round, the bench included.',
      wildcard:
        'Wildcard — transfers are free in this round, with no penalty for going over the limit. '
        + 'This chip exists only in a series of nine rounds or more.',
    },

    scoringTitle: 'Scoring table',
    scoringColumns: {
      event: 'Event',
      gk: 'GK',
      def: 'DEF',
      mid: 'MID',
      fwd: 'FWD',
    },
    scoringLegend: 'GK — goalkeeper, DEF — defender, MID — midfielder, FWD — forward.',
    scoringLabels: {
      appearance: 'Appearance (under 60 minutes)',
      played60: 'Played 60 minutes or more',
      goal: 'Goal',
      assist: 'Assist',
      cleanSheet: 'Clean sheet (with 60+ minutes)',
      goalsConceded: 'Every two goals conceded',
      penaltyMissed: 'Penalty missed',
      yellowCard: 'Yellow card',
      secondYellow: 'Second yellow',
      redCard: 'Red card',
      ownGoal: 'Own goal',
    },
    scoringNotes: {
      cleanSheet:
        'A clean sheet counts the goals conceded while the player was on the pitch: a defender '
        + 'who played 60 minutes and came off on 70 keeps the clean sheet even if the team '
        + 'concedes on 85. Goals conceded are counted the same way, so three conceded cost −1 '
        + 'rather than −3: a point goes for every full two goals.',
      position:
        'A player’s position is fixed for the whole series and does not change from round to '
        + 'round, even if the coach plays them elsewhere. The position is shown on the player '
        + 'card and sets both the price and the rules that score them.',
      technicalDefeat:
        'A match awarded by decision (a technical defeat) scores for nobody: there is no played '
        + 'match behind such a result.',
    },

    dataTitle: 'What the data source does not provide',
    dataLead:
      'Not everything that scored nothing is a mistake. The limits below are known, which is '
      + 'why the rules state them openly.',
    data: {
      saves:
        'Saves and saved penalties do not score. The source returned no save at all across the '
        + '172 matches played in the 2026 season, so the rule was not introduced. The loss is '
        + 'offset by the price of a goalkeeper clean sheet: 6 points instead of 4.',
      assist:
        'An assist scores where the source names the assisting player. That is known for about '
        + 'half of the goals, and never for penalties — where there is no pass to speak of.',
      recalculation:
        'When a match report changes, the points recalculate on their own: a goal ruled out by '
        + 'VAR, a card added, a scorer corrected. A cancelled event does not vanish from the '
        + 'breakdown — the line stays struck through, at its old price, so it is clear why the '
        + 'score went down.',
      status:
        'A round score passes three states: “Matches in progress” — the score will still move, '
        + '“Provisional” — the matches are played but the report may be corrected, and '
        + '“Final” — the score is closed and recalculation no longer touches it.',
    },
  },

  privacy: {
    metaTitle: 'Privacy policy — QFL Fantasy',
    metaDescription:
      'What data QFL Fantasy collects, where it is stored, and what leaves Kazakhstan.',
    title: 'Privacy policy',
    updatedLabel: 'Updated',

    draftTitle: 'This is a draft',
    draftBody:
      'Below is what the app actually collects and where it keeps it. The legal wording still '
      + 'has to be reviewed by a lawyer, so until the app is published this document is '
      + 'informational.',

    guestTitle: 'Without an account',
    guestBody:
      'Open the app without signing up and the only record on the server is about the device '
      + 'itself: the push token, the platform (iOS or Android), the app version, the language, '
      + 'the time zone, quiet hours, the notification category switches and the club you picked '
      + 'as your favourite. That record holds neither your name nor your phone number.',

    accountTitle: 'With an account',
    accountBody:
      'Signing in by phone stores the number and passes it to an SMS operator to deliver the '
      + 'code. Signing in with Apple stores the permanent identifier Apple issues and an email '
      + 'address — Apple may substitute a hidden address for the real one. On top of that: the '
      + 'name you enter, your favourite club and the interface language.',

    fantasyTitle: 'Game data',
    fantasyBody:
      'Your fantasy team name, your squads by round, transfers, points and mini-league '
      + 'membership are stored. Other members of a league you join can see your team name.',

    whereTitle: 'Where the data is stored',
    whereBody:
      'The main database runs on a server in Kazakhstan: personal data of Kazakhstan citizens '
      + 'has to be stored inside the country.',

    outsideTitle: 'What leaves Kazakhstan',
    outside: {
      push:
        'Push notifications are delivered through Google Firebase: the device token and the '
        + 'notification text pass through that service.',
      sentry:
        'Crash reports go to Sentry. Phone numbers, sign-in codes and tokens are scrubbed from '
        + 'the report beforehand.',
      analytics:
        'Usage statistics go to Firebase Analytics. An event carries no identifier of a person: '
        + 'accounts are not attached to events, and the statistics are gathered under the '
        + 'anonymous instance identifier Firebase issues itself.',
    },

    notCollectedTitle: 'What is not collected',
    notCollectedBody:
      'No location, no contact list, no photos, no payment data. The app carries no advertising '
      + 'and no third-party ad trackers. This site itself has no analytics: it is a set of '
      + 'static pages and calls no API at all.',

    deletionTitle: 'Deleting your data',
    deletionBody:
      'Deleting an account from inside the app is not built yet — it has to appear before the '
      + 'app reaches the stores. Notifications can be switched off by category at any time, and '
      + 'signing out detaches the device from the account.',

    contactTitle: 'Contact',
    contactBody: 'A contact address will be published before the app is released.',
  },

  footer: {
    rights: '© 2026 QFL Fantasy',
    note: 'A static site: no analytics, no cookies.',
  },
}
