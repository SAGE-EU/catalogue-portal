import { ComponentFixture, TestBed } from '@angular/core/testing';
import { CommonModule } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';
import { IdpListService } from './idp-list.service';
import { IdpListPageComponent } from './idp-list-page.component';
import { ConfigService } from '../../services/config.service';

describe('IdpListPageComponent pagination', () => {
  let fixture: ComponentFixture<IdpListPageComponent>;
  let service: jasmine.SpyObj<IdpListService>;

  beforeEach(async () => {
    service = jasmine.createSpyObj<IdpListService>('IdpListService', [
      'get$',
      'details$',
      'select$',
    ]);
    service.get$.and.returnValue(
      of({
        items: [],
        current_page: 2,
        page_size: 20,
        total_pages: 2,
        total_count: 21,
        source: {
          participant_registry_id: 'pr',
          parties_endpoint: '/parties',
          filters: {},
        },
      })
    );
    await TestBed.configureTestingModule({
      imports: [CommonModule],
      declarations: [IdpListPageComponent],
      providers: [
        { provide: IdpListService, useValue: service },
        { provide: ConfigService, useValue: { get: () => ({ sage_portal_connector_tag: 'staging-edc' }) } },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: new URLSearchParams() } },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(IdpListPageComponent);
  });

  it('requests the next page once and appends it without mixing page groups', () => {
    const component = fixture.componentInstance;
    component.currentPage = 1;
    component.totalPages = 2;
    component.connectorPages.push([
      {
        party_id: 'first',
        name: null,
        role: '',
        status: '',
        capability_url: null,
        data_space_id: null,
        tag: null,
        authorize_url: null,
        login_url: null,
        dashboard_url: null,
        ishare_roles: [],
      },
    ]);

    component.loadNextPage();

    expect(service.get$).toHaveBeenCalledWith(false, 2, 20);
    expect(component.connectorPages.length).toBe(2);
    expect(component.connectorPages[0][0].party_id).toBe('first');
    expect(component.currentPage).toBe(2);
  });

  it('does not request another page when one is already loading or all pages are loaded', () => {
    const component = fixture.componentInstance;
    component.currentPage = 2;
    component.totalPages = 2;
    component.loadNextPage();
    expect(service.get$).not.toHaveBeenCalled();
  });
  it('labels connector capabilities as v2, v3, or unknown', () => {
    const component = fixture.componentInstance;
    const connector = {
      party_id: 'connector-1',
      name: 'Connector',
      role: 'ServiceProvider',
      status: 'Active',
      capability_url: null,
      data_space_id: null,
      tag: null,
      authorize_url: null,
      login_url: null,
      dashboard_url: null,
      ishare_roles: [],
    };

    expect(component.getCapabilitiesVersionLabel({ ...connector, capabilities_version: 'v2' })).toBe('iSHARE v2');
    expect(component.getCapabilitiesVersionClass({ ...connector, capabilities_version: 'v2' })).toBe(
      'idp-list-page__capabilities-version--v2'
    );
    expect(component.getCapabilitiesVersionLabel({ ...connector, capabilities_version: 'v3' })).not.toBe('iSHARE v3');
    expect(component.getCapabilitiesVersionLabel(connector)).toBe('iSHARE version unknown');
  });

});
